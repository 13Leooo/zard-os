"""Fixed debug signing helpers. Never print keystore contents or passwords."""
import argparse
import base64
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ALIAS = 'zard-dev'
APP_ID = 'dev.zard.home'
REPO = Path(__file__).resolve().parents[2]


def fail(message):
    raise ValueError(message)


def fingerprint(value):
    value = value.strip().replace(':', '').lower()
    if not re.fullmatch(r'[0-9a-f]{64}', value):
        fail('Expected certificate SHA-256 must contain 64 hex digits.')
    return value


def required(name):
    value = os.environ.get(name, '')
    if not value:
        fail(f'Missing required setting: {name}')
    return value


def run(command, env=None):
    result = subprocess.run(command, env=env, capture_output=True)
    if result.returncode:
        # Tool diagnostics can contain sensitive arguments; never forward them.
        fail(f'{Path(str(command[0])).name} failed (exit {result.returncode}). Check settings locally.')
    return result.stdout


def keytool():
    executable = Path(os.environ.get('JAVA_HOME', '')) / 'bin' / ('keytool.exe' if os.name == 'nt' else 'keytool')
    return str(executable) if executable.is_file() else (shutil.which('keytool') or fail('JDK keytool is required.'))


def private_write(path, data):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(data)


def certificate(path, password):
    env = os.environ.copy()
    env['ZARD_TOOL_PASSWORD'] = password
    der = run([keytool(), '-exportcert', '-keystore', str(path), '-storetype', 'PKCS12',
               '-alias', ALIAS, '-storepass:env', 'ZARD_TOOL_PASSWORD'], env)
    return hashlib.sha256(der).hexdigest()


def create_key(directory, password):
    directory = directory.expanduser().resolve()
    if directory == REPO or REPO in directory.parents:
        fail('Keep signing keys outside the repository.')
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    path = directory / 'zard-dev.p12'
    env = os.environ.copy()
    env['ZARD_TOOL_PASSWORD'] = password
    run([keytool(), '-genkeypair', '-noprompt', '-storetype', 'PKCS12', '-keystore', str(path),
         '-alias', ALIAS, '-keyalg', 'RSA', '-keysize', '3072', '-sigalg', 'SHA256withRSA',
         '-validity', '10000', '-dname', 'CN=Zard OS Development,O=Zard OS',
         '-storepass:env', 'ZARD_TOOL_PASSWORD', '-keypass:env', 'ZARD_TOOL_PASSWORD'], env)
    path.chmod(0o600)
    digest = certificate(path, password)
    private_write(directory / 'keystore.base64', base64.b64encode(path.read_bytes()))
    (directory / 'certificate-sha256.txt').write_text(digest + '\n', encoding='utf-8')
    return digest


def prepare(directory):
    encoded = required('ZARD_KEYSTORE_BASE64')
    password = required('ZARD_KEYSTORE_PASSWORD')
    expected = fingerprint(required('ZARD_SIGNER_SHA256'))
    directory = directory.expanduser().resolve()
    if directory == REPO or REPO in directory.parents:
        fail('Temporary signing keys must be outside the repository.')
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    path = directory / 'zard-dev.p12'
    try:
        private_write(path, base64.b64decode(encoded.strip(), validate=True))
        actual = certificate(path, password)
        if actual != expected:
            fail('Keystore certificate SHA-256 does not match the pinned fingerprint.')
        # Only a non-secret path is exported; passwords remain in step environment variables.
        if 'GITHUB_ENV' in os.environ:
            with open(os.environ['GITHUB_ENV'], 'a', encoding='utf-8') as output:
                output.write(f'ZARD_KEYSTORE_PATH={path}\n')
        return path
    except Exception:
        path.unlink(missing_ok=True)
        raise


def sdk_tool(sdk, name):
    suffix = '.bat' if os.name == 'nt' and name == 'apksigner' else ('.exe' if os.name == 'nt' else '')
    path = sdk / 'build-tools' / '35.0.0' / (name + suffix)
    if not path.is_file():
        fail(f'Android build-tools 35.0.0 {name} is required.')
    return str(path)


def inspect_apk(apk, sdk):
    if not apk.is_file():
        fail('APK not found.')
    output = run([sdk_tool(sdk, 'apksigner'), 'verify', '--print-certs', str(apk)]).decode()
    digests = re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]+)$', output, re.M)
    if len(digests) != 1:
        fail('APK must have exactly one verified signer.')
    info = run([sdk_tool(sdk, 'aapt'), 'dump', 'badging', str(apk)]).decode()
    package = re.search(r"^package: name='([^']+)' versionCode='(\d+)'", info, re.M)
    if not package or package[1] != APP_ID:
        fail('Unexpected APK applicationId.')
    return {'applicationId': package[1], 'versionCode': int(package[2]),
            'certificateSha256': fingerprint(digests[0]),
            'apkSha256': hashlib.sha256(apk.read_bytes()).hexdigest()}


def verify(apk, sdk, expected):
    report = inspect_apk(apk, sdk)
    if report['certificateSha256'] != fingerprint(expected):
        fail('APK certificate SHA-256 does not match the pinned fingerprint.')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    create = sub.add_parser('create-key')
    create.add_argument('--directory', type=Path, required=True)
    prep = sub.add_parser('prepare-ci')
    prep.add_argument('--directory', type=Path, required=True)
    for name in ['verify-apk', 'compare-apks']:
        cmd = sub.add_parser(name)
        cmd.add_argument('--sdk-root', type=Path, default=Path(os.environ.get('ANDROID_HOME', '.')))
        if name == 'verify-apk':
            cmd.add_argument('--apk', type=Path, required=True)
            cmd.add_argument('--report', type=Path, required=True)
        else:
            cmd.add_argument('--first', type=Path, required=True)
            cmd.add_argument('--second', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'create-key':
        password = getpass.getpass('New keystore password (16+ characters; save in a password manager): ')
        if len(password) < 16 or password != getpass.getpass('Confirm password: '):
            fail('Passwords must match and contain at least 16 characters.')
        digest = create_key(args.directory, password)
        print('Created encrypted PKCS12 key outside the repository. Password was not saved.')
        print('Public certificate SHA-256:', digest)
    elif args.command == 'prepare-ci':
        prepare(args.directory)
        print('Fixed signing key restored and certificate verified.')
    elif args.command == 'verify-apk':
        report = verify(args.apk, args.sdk_root, required('ZARD_SIGNER_SHA256'))
        if report['versionCode'] != int(required('ZARD_VERSION_CODE')):
            fail('APK versionCode does not match this build.')
        report['commit'] = os.environ.get('GITHUB_SHA', '')
        report['runId'] = os.environ.get('GITHUB_RUN_ID', '')
        args.report.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report)) # Public certificate and build metadata only.
    else:
        expected = required('ZARD_SIGNER_SHA256')
        first = verify(args.first, args.sdk_root, expected)
        second = verify(args.second, args.sdk_root, expected)
        if second['versionCode'] <= first['versionCode']:
            fail('Second APK must have a larger versionCode (use two distinct workflow runs).')
        print('PASS: same applicationId, same pinned certificate, increasing versionCode.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        print(f'Signing check failed: {error}', file=sys.stderr)
        sys.exit(1)
