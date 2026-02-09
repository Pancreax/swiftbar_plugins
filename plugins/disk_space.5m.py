#!/usr/bin/env python3

import os
import shutil
import concurrent.futures

# Get the directory where this script is located
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

def get_folder_size(folder):
    total_size = 0
    for dirpath, dirnames, filenames in os.walk(folder):
        for f in filenames:
            fp = os.path.join(dirpath, f)
            if not os.path.islink(fp):
                total_size += os.path.getsize(fp)
    return total_size

def human_readable_size(size, decimal_places=2):
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            break
        size /= 1024.0
    return f"{size:.{decimal_places}f}{unit}"

home = os.path.expanduser("~")
folders = {
    "Xcode DerivedData": f'{home}/Library/Developer/Xcode/DerivedData/',
    "iOS DeviceSupport": f'{home}/Library/Developer/Xcode/iOS DeviceSupport',
    "iOS Simulators": f'{home}/Library/Developer/CoreSimulator/Devices/',
    "iOS Simulator Cache": f'/Library/Developer/CoreSimulator/Caches/',
    "iOS Simulator Runtime": f'/System/Library/AssetsV2/com_apple_MobileAsset_iOSSimulatorRuntime/',
    "Pub Cache": f'{home}/.pub-cache/',
    "Gradle Cache": f'{home}/.gradle/caches/',
    "Android Emulators": f'{home}/.android/avd/',
    "Android System-Images": f'{home}/Library/Android/sdk/system-images/',
    "Android NDK": f'{home}/Library/Android/sdk/ndk/',
    "Android Platforms": f'{home}/Library/Android/sdk/platforms/',
    "Android Build-Tools": f'{home}/Library/Android/sdk/build-tools/',
    "ASDF Installs": f'{home}/.asdf/installs/',
    "Jadx Cache": f'{home}/Library/Caches/io.github.skylot.jadx/',
    "HuggingFace Cache": f'{home}/.cache/huggingface/',
}

print(f"Free Space: {human_readable_size(shutil.disk_usage('/').free)}")
print("---")

with concurrent.futures.ThreadPoolExecutor() as executor:
    future_to_folder = {executor.submit(get_folder_size, folder): folder_name for folder_name, folder in folders.items() if os.path.exists(folder)}
    
    folder_sizes = {}
    for future in concurrent.futures.as_completed(future_to_folder):
        folder_name = future_to_folder[future]
        try:
            size = future.result()
            folder_sizes[folder_name] = size
        except Exception as exc:
            print(f'{folder_name} generated an exception: {exc}')

    for folder_name, folder in folders.items():
        if folder_name in folder_sizes:
            size = human_readable_size(folder_sizes[folder_name])
            # Use helper script to copy path to clipboard
            helper_script = os.path.join(SCRIPT_DIR, '.copy_path.py')
            print(f'{folder_name}: {size} | shell={helper_script} param1="{folder}" terminal=false refresh=false')