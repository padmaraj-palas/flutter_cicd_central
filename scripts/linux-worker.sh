#!/usr/bin/env bash
# Execute the central Linux build or upload runner with the mounts it needs.
set +x
set -euo pipefail

runner=${1:?Select the build or upload runner}
action=${CI_ACTION:?Missing CI_ACTION}
platform=${CI_PLATFORM:-}
app="${WORKSPACE:?}/app"
tools=${CI_ROOT:?}
mounts=()
options=()

bind_mount() {
    # Docker --mount is CSV, including when a Jenkins workspace contains quotes or commas.
    local escaped=${1//\"/\"\"}
    mounts+=(--mount "type=bind,\"source=$escaped\",\"target=$escaped\"${2:+,$2}")
}

credential_mount() {
    local path=${!1:-}
    if [[ $path != /* || ! -f $path || ! -r $path ]]; then
        echo "Missing readable absolute credential file for $1." >&2
        exit 1
    fi
    bind_mount "$path" readonly
    options+=(-e "$1")
}

bind_mount "$tools" readonly
case "$runner:$action" in
    build:validate|build:quality|build:build)
        if [[ $action == validate ]]; then
            bind_mount "$app" readonly
        else
            bind_mount "$app"
            options+=(-v flutter-pub-cache:/root/.pub-cache -v gradle-cache:/root/.gradle
                      -v flutter-ndk-cache:/opt/android-sdk/ndk)
        fi
        DART_DEFINES=$(cat "${CI_DART_DEFINES_INPUT:?}")
        export DART_DEFINES
        options+=(-w "$app" -e PYTHONDONTWRITEBYTECODE=1 -e BUILD_MODE -e PLATFORM
                  -e CI_APP_BUILD_NUMBER -e CI_RESERVATION_TOKEN -e APP_COMMIT -e CI_COMMIT
                  -e JOB_NAME -e BUILD_NUMBER -e BUILD_URL -e FLUTTER_PROJECT_DIR -e DART_DEFINES -e DART_DEFINE_FILE
                  -e ANDROID_APPLICATION_ID -e IOS_BUNDLE_ID -e ANDROID_FLAVOR -e IOS_SCHEME
                  -e ANDROID_RELEASE_SIGNING -e ANDROID_ARTIFACT_TYPE)
        command=(python3 "$tools/scripts/build.py" "$action" --project "$app")
        if [[ $action == build ]]; then
            command+=(--platform "${platform:?Missing build platform}" --no-pub)
            if [[ $platform == android && ${BUILD_MODE:-} == release && ${ANDROID_RELEASE_SIGNING:-} == jenkins ]]; then
                credential_mount ANDROID_KEYSTORE_FILE
                options+=(-e ANDROID_STORE_PASSWORD -e ANDROID_KEY_ALIAS -e ANDROID_KEY_PASSWORD)
            fi
        fi
        ;;
    upload:prepare|upload:validate|upload:verify|upload:upload)
        options+=(-v flutter-upload-gems:/opt/upload-gems -e BUNDLE_FROZEN=true
                  -e BUNDLE_PATH=/opt/upload-gems -e "BUNDLE_GEMFILE=$tools/scripts/upload/Gemfile")
        if [[ $action == prepare ]]; then
            options+=(-w "$tools/scripts/upload")
            command=(sh -c 'bundle check || bundle install')
        else
            options+=(-w "$tools" -e PYTHONDONTWRITEBYTECODE=1 -e BUILD_MODE -e PLATFORM
                      -e CI_PUBLICATION_ALLOWED -e CI_RESERVATION_TOKEN -e ANDROID_BUILD_NUMBER -e IOS_BUILD_NUMBER
                      -e APP_COMMIT -e FLUTTER_PROJECT_DIR -e ANDROID_APPLICATION_ID -e IOS_BUNDLE_ID
                      -e IOS_EXPORT_METHOD -e ANDROID_UPLOAD_DESTINATION -e IOS_UPLOAD_DESTINATION
                      -e WEB_UPLOAD_DESTINATION -e ACR_LOGIN_SERVER -e ACR_CREDENTIALS_ID -e WEB_IMAGE_REPOSITORY
                      -e WEB_IMAGE_TAG -e ANDROID_ARTIFACT_TYPE -e FIREBASE_ANDROID_APP_ID -e FIREBASE_IOS_APP_ID
                      -e FIREBASE_GROUPS -e FIREBASE_CREDENTIALS_ID -e GOOGLE_PLAY_CREDENTIALS_ID
                      -e APPSTORE_API_KEY_CREDENTIALS_ID -e GOOGLE_PLAY_TRACK -e GOOGLE_PLAY_RELEASE_STATUS
                      -e UPLOAD_RELEASE_NOTES)
            command=(python3 "$tools/scripts/upload.py" "$action")
            if [[ $action != validate ]]; then
                bind_mount "$app" readonly
                command+=(--project "$app" --platform "${platform:?Missing upload platform}")
            fi
            if [[ $action == upload ]]; then
                case "${ANDROID_UPLOAD_DESTINATION:-none}" in
                    firebase) credential_mount FIREBASE_CREDENTIALS_FILE ;;
                    google)   credential_mount GOOGLE_PLAY_CREDENTIALS_FILE ;;
                esac
            fi
        fi
        ;;
    *)
        echo 'Unknown central worker action.' >&2
        exit 1
        ;;
esac

exec docker run --rm "${mounts[@]}" "${options[@]}" "${FLUTTER_IMAGE:?}" "${command[@]}"
