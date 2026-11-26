# Main ledfx-android entry point
# Requests permissions and kicks off LedFx service
# If running on Android TV, serves leanback UI instead of typical LedFx UI

import sys
import logging
import time
import threading

from jnius import autoclass, cast, java_method, PythonJavaClass
from android.permissions import check_permission, request_permissions, Permission
from android.broadcast import BroadcastReceiver

from leanback import is_leanback, serve as serve_leanback

logger = logging.getLogger('ledfx-android')

permissions_list = [
    Permission.RECORD_AUDIO
]


def main():

    mActivity = autoclass('org.kivy.android.PythonActivity').mActivity
    mActivity.mOpenExternalLinksInBrowser = True

    validate_permissions()
    
    small_icon = 'icon'
    title = 'LedFx'
    content = 'LedFx is running in the background'
    args = ''
    service = autoclass('com.skidfx.ledfxautoconnect.ServiceLedfx')
    service.start(mActivity, small_icon, title, content, args)
    
    def exit_handler(context, intent):
        print('Received exit signal. Stopping service and exiting...')
        service.stop(mActivity)
        mActivity.finish()
        sys.exit()
    
    BroadcastReceiver(
        exit_handler,
        actions=['com.skidfx.ledfxautoconnect.EXIT_APP']
    ).start()
    
    # Bluetooth access is optional. Request it only when the user
    # explicitly selects Bluetooth functionality in the LedFx UI.
    def request_bluetooth_permission(context, intent):
        try:
            BuildVersion = autoclass("android.os.Build$VERSION")

            # Android 11 and older use manifest Bluetooth permissions.
            if BuildVersion.SDK_INT < 31:
                return

            bluetooth_connect = "android.permission.BLUETOOTH_CONNECT"

            if not check_permission(bluetooth_connect):
                request_permissions([bluetooth_connect])

        except Exception:
            logger.exception("Could not request Bluetooth permission")

    bluetooth_permission_receiver = BroadcastReceiver(
        request_bluetooth_permission,
        actions=["com.skidfx.ledfxautoconnect.REQUEST_BLUETOOTH_PERMISSION"]
    )
    bluetooth_permission_receiver.start()

    if is_leanback():
        serve_leanback()
    else:
        # Sleep this thread to let webview UI run while foreground service is running
        while True:
            time.sleep(1)


def validate_permissions():
    """Ensures all required permissions have been granted. If no, request them. If user denies, show a toast and shut down app.
    """
    
    event = threading.Event()
    
    def permissions_callback(permissions, results):
        # Ensure we have all required permissions to run LedFx
        if not all(results):
            
            Toast = autoclass('android.widget.Toast')
            String = autoclass('java.lang.String')
            mActivity = autoclass('org.kivy.android.PythonActivity').mActivity
            msg = 'Please enable required permissions in app settings.'
            
            mActivity.runOnUiThread(
                lambda: Toast.makeText(
                    mActivity,
                    cast('java.lang.CharSequence', String(msg)),
                    Toast.LENGTH_LONG
                ).show()
            )

        event.set()

    # Trigger permission dialogues
    request_permissions(
        permissions_list,
        permissions_callback
    )
    
    # Wait for user to respond to permission requests
    event.wait()


if __name__ == '__main__':
    main()
