package dev.zard.home

import android.app.admin.DeviceAdminReceiver

/** Only the force-lock policy is declared; activation always uses Android's consent UI. */
class LockAdminReceiver : DeviceAdminReceiver()
