// Central CI repository. The Flutter repository receives no CI files.
// Persist the random allocator identity on this Jenkins run, not in a workspace.
// The owner guard discards env values copied into a replay/restarted/new run.
def ensureReservationIdentity() {
    def started = "${currentBuild.startTimeInMillis}"
    def number = "${currentBuild.number}"
    def job = env.JOB_NAME ?: ''
    if (!(started ==~ /[1-9][0-9]*/) || !(number ==~ /[1-9][0-9]*/) ||
        !job.trim() || job != job.trim() || job.find(/[\r\n\x00-\x1f\x7f]/)) {
        error('Missing Jenkins run metadata for reservation identity')
    }
    def owner = "${started}:${number}:${job}"
    def uuidPattern = /[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}/
    if (env.CI_RESERVATION_OWNER == owner) {
        if (!((env.CI_RESERVATION_TOKEN ?: '') ==~ uuidPattern)) {
            error('Invalid persisted reservation identity; refusing to allocate another build number')
        }
        return env.CI_RESERVATION_TOKEN
    }
    def token = sh(returnStdout: true, script: '''
        set -eu
        python3 -c 'import uuid; print(uuid.uuid4())'
    ''').trim()
    if (!(token ==~ uuidPattern)) { error('Could not create a valid reservation identity') }
    // EnvActionImpl saves each assignment on the run. Write token first so a
    // crash before the owner write cannot validate a copied token for a new run.
    env.CI_RESERVATION_TOKEN = token
    env.CI_RESERVATION_OWNER = owner
    return token
}

def checkoutSources() {
    if (!env.CI_COUNTER_NODE || !env.NODE_NAME || env.NODE_NAME in ['built-in', 'master'] || env.NODE_NAME == env.CI_COUNTER_NODE) {
        error('Application builds require an isolated agent distinct from the controller/counter node')
    }
    dir('ci-platform') {
        deleteDir()
        def revision = checkout(changelog: false, poll: false, scm: scm)
        if (env.CI_COMMIT) { sh 'git checkout --detach "$CI_COMMIT"' }
        else { env.CI_COMMIT = revision.GIT_COMMIT }
        env.CI_ROOT = pwd()
    }
    dir('app') {
        deleteDir()
        def firstCheckout = !env.APP_COMMIT
        def revision = checkout(changelog: firstCheckout, poll: firstCheckout, scm: [
            $class: 'GitSCM',
            branches: [[name: firstCheckout ? (params.APP_BRANCH.startsWith("refs/heads/") ? params.APP_BRANCH : "*/${params.APP_BRANCH}") : env.APP_COMMIT]],
            userRemoteConfigs: [[url: params.APP_REPOSITORY_URL, credentialsId: params.APP_CREDENTIALS_ID ?: '']],
            extensions: []
        ])
        if (firstCheckout) { env.APP_COMMIT = revision.GIT_COMMIT }
        if (!(env.APP_COMMIT ==~ /[0-9a-fA-F]{40,64}/)) { error('Missing application commit') }
        sh 'test "$(git rev-parse HEAD)" = "$APP_COMMIT"'
    }
    // Write the saved text verbatim; Jenkins environment expansion can alter literal dollar signs.
    dir(pwd(tmp: true)) {
        writeFile file: 'dart-defines.json', text: params.DART_DEFINES ?: '{}', encoding: 'UTF-8'
        env.CI_DART_DEFINES_INPUT = "${pwd()}/dart-defines.json"
    }
}
def linuxWorker(String runner, String action, String platform = '') {
    def buildNumber = platform ? env."${platform.toUpperCase()}_BUILD_NUMBER" : ''
    withEnv(["CI_RUNNER=${runner}", "CI_ACTION=${action}", "CI_PLATFORM=${platform}",
             "CI_APP_BUILD_NUMBER=${buildNumber ?: ''}"]) {
        sh 'bash "$CI_ROOT/scripts/linux-worker.sh" "$CI_RUNNER"'
    }
}

def archiveOutput(String platform) {
    def directory = params.FLUTTER_PROJECT_DIR ?: '.'
    def project = directory == '.' ? 'app' : "app/${directory}"
    def output = "${project}/build/ci/${params.BUILD_MODE}/${platform}"
    def artifact = platform == 'web' ? 'app.zip' :
        (platform == 'android' ? "app.${params.ANDROID_ARTIFACT_TYPE ?: (params.BUILD_MODE == 'debug' ? 'apk' : 'aab')}" :
        (params.BUILD_MODE == 'debug' ? 'app.zip' : 'app.ipa'))
    withEnv(["CI_ARCHIVE_OUTPUT=${output}", "CI_ARCHIVE_ARTIFACT=${artifact}"]) {
        sh 'python3 "$CI_ROOT/scripts/build_metadata.py" verify-archive --output "$CI_ARCHIVE_OUTPUT" --artifact "$CI_ARCHIVE_ARTIFACT"'
    }
    for (file in [artifact, 'BUILD.json']) {
        archiveArtifacts artifacts: "${output}/${file}", fingerprint: true, followSymlinks: false, allowEmptyArchive: false
    }
}

// Saved public job values only. Missing upload fields preserve older build-only jobs.
def uploadEnvironment() {
    def keys = ['ANDROID_UPLOAD_DESTINATION', 'IOS_UPLOAD_DESTINATION', 'WEB_UPLOAD_DESTINATION',
                'FIREBASE_ANDROID_APP_ID', 'FIREBASE_IOS_APP_ID', 'FIREBASE_GROUPS',
                'FIREBASE_CREDENTIALS_ID', 'GOOGLE_PLAY_CREDENTIALS_ID', 'APPSTORE_API_KEY_CREDENTIALS_ID',
                'GOOGLE_PLAY_TRACK', 'GOOGLE_PLAY_RELEASE_STATUS', 'UPLOAD_RELEASE_NOTES', 'PLATFORM', 'ANDROID_ARTIFACT_TYPE',
                'ACR_LOGIN_SERVER', 'ACR_CREDENTIALS_ID', 'WEB_IMAGE_REPOSITORY', 'WEB_IMAGE_TAG']
    return keys.collect { key -> "${key}=${params[key] ?: ''}" }
}

def uploadWebImage() {
    if (!params.ACR_CREDENTIALS_ID) { error('Configure ACR_CREDENTIALS_ID') }
    withEnv(uploadEnvironment() + ["CI_APP_REPOSITORY=${params.APP_REPOSITORY_URL}"]) {
        withCredentials([usernamePassword(credentialsId: params.ACR_CREDENTIALS_ID,
                          usernameVariable: 'ACR_USERNAME', passwordVariable: 'ACR_PASSWORD')]) {
            sh '''
                set +x
                set -eu
                python3 "$CI_ROOT/scripts/web_image.py" --project "$WORKSPACE/app"
            '''
        }
    }
    def directory = params.FLUTTER_PROJECT_DIR ?: '.'
    def project = directory == '.' ? 'app' : "app/${directory}"
    def receipt = "${project}/build/ci/${params.BUILD_MODE}/web/IMAGE.json"
    if (!fileExists(receipt)) { error('Missing published Web image receipt') }
    archiveArtifacts artifacts: receipt, fingerprint: true, followSymlinks: false, allowEmptyArchive: false

}

// The counter host performs only trusted state transitions. It is not held while
// waiting for a publication lock or while a provider accepts an artifact.
def publicationState(String action, String platform) {
    if (!(action in ['begin', 'finish']) || !(platform in ['android', 'ios'])) {
        error('Invalid native publication state transition')
    }
    if (!(env.CI_COMMIT ==~ /[0-9a-fA-F]{40,64}/)) { error('Missing pinned tooling revision for publication guard') }
    node("${params.COUNTER_AGENT_LABEL ?: 'flutter-counter'}") {
        if (!env.CI_COUNTER_NODE || env.NODE_NAME in ['built-in', 'master'] || env.NODE_NAME != env.CI_COUNTER_NODE) {
            error('Publication state must use the same persistent counter node as reservation')
        }
        dir('ci-publication-tools') {
            deleteDir()
            checkout(changelog: false, poll: false, scm: scm)
            sh 'git checkout --detach "$CI_COMMIT"'
            withEnv(["CI_PUBLISH_PLATFORM=${platform}", "CI_PUBLISH_ACTION=${action}"]) {
                sh '''
                    set -eu
                    python3 scripts/publication_guard.py
                '''
            }
        }
    }
}

def orderedNativeUpload(String platform, Closure upload) {
    if (!(platform in ['android', 'ios'])) { error('Publication ordering supports Android and iOS only') }
    def identity = params[platform == 'android' ? 'ANDROID_APPLICATION_ID' : 'IOS_BUNDLE_ID']
    if (!identity || !(identity ==~ /[A-Za-z0-9][A-Za-z0-9_.-]*/)) { error('Missing native app identity for publication lock') }
    // Intentionally independent of job, environment, and upload destination.
    lock(resource: "flutter-publish-${platform}-${identity}") {
        publicationState('begin', platform)
        upload.call()
        // Failed/interrupted uploads retain a durable pending state for manual
        // reconciliation; never guess whether the remote service accepted them.
        publicationState('finish', platform)
    }
}

// Known local artifact/provenance failures must not create a pending publication.
def verifyNativeUpload(String platform) {
    withEnv(uploadEnvironment()) {
        if (platform == 'android') { linuxWorker('upload', 'verify', 'android') }
        else {
            sh '''
                set -eu
                python3 "$CI_ROOT/scripts/upload.py" verify --project "$WORKSPACE/app" --platform ios
            '''
        }
    }
}

def uploadArtifact(String platform) {
    def destination = params["${platform.toUpperCase()}_UPLOAD_DESTINATION"] ?: 'none'
    if (destination == 'none') { return }
    if (platform == 'web') { uploadWebImage(); return }
    // Install trusted central dependencies before binding publishing credentials.
    if (platform == 'android') { linuxWorker('upload', 'prepare') }
    if (platform == 'ios') {
        sh '''
            set -eu
            export BUNDLE_GEMFILE="$CI_ROOT/scripts/upload/Gemfile"
            export BUNDLE_PATH="$CI_ROOT/.upload-gems"
            export BUNDLE_FROZEN=true
            cd "$CI_ROOT/scripts/upload"
            bundle check || bundle install
        '''
    }
    def credential = destination == 'firebase' ? 'FIREBASE_CREDENTIALS_ID' :
        (destination == 'google' ? 'GOOGLE_PLAY_CREDENTIALS_ID' : 'APPSTORE_API_KEY_CREDENTIALS_ID')
    def binding = destination == 'firebase' ? 'FIREBASE_CREDENTIALS_FILE' :
        (destination == 'google' ? 'GOOGLE_PLAY_CREDENTIALS_FILE' : 'APPSTORE_API_KEY_FILE')
    if (!params[credential]) { error("Configure ${credential}") }
    verifyNativeUpload(platform)
    orderedNativeUpload(platform) {
        withEnv(uploadEnvironment() + ['CI_PUBLICATION_ALLOWED=true']) {
            withCredentials([file(credentialsId: params[credential], variable: binding)]) {
                if (platform == 'android') { linuxWorker('upload', 'upload', 'android') }
                else {
                    sh '''
                        set +x
                        set -eu
                        export BUNDLE_GEMFILE="$CI_ROOT/scripts/upload/Gemfile"
                        export BUNDLE_PATH="$CI_ROOT/.upload-gems"
                        export BUNDLE_FROZEN=true
                        python3 "$CI_ROOT/scripts/upload.py" upload --project "$WORKSPACE/app" --platform ios
                    '''
                }
            }
        }
    }
}

pipeline {
    agent none
    options {
        timestamps()
        disableConcurrentBuilds()
        skipDefaultCheckout(true)
        timeout(time: 120, unit: 'MINUTES')
    }
    // Define all public values in the job's Configure page.
    environment {
        PLATFORM = "${params.PLATFORM}"
        BUILD_MODE = "${params.BUILD_MODE}"
        ANDROID_ARTIFACT_TYPE = "${params.ANDROID_ARTIFACT_TYPE ?: (params.BUILD_MODE == 'debug' ? 'apk' : 'aab')}"
        FLUTTER_PROJECT_DIR = "${params.FLUTTER_PROJECT_DIR ?: '.'}"
        DART_DEFINE_FILE = "${params.DART_DEFINE_FILE ?: ''}"
        ANDROID_APPLICATION_ID = "${params.ANDROID_APPLICATION_ID ?: ''}"
        IOS_BUNDLE_ID = "${params.IOS_BUNDLE_ID ?: ''}"
        FLUTTER_IMAGE = "${params.FLUTTER_IMAGE ?: ''}"
        ANDROID_RELEASE_SIGNING = "${params.ANDROID_RELEASE_SIGNING ?: ''}"
        ANDROID_FLAVOR = "${params.ANDROID_FLAVOR ?: ''}"
        IOS_TEAM_ID = "${params.IOS_TEAM_ID ?: ''}"
        IOS_EXPORT_METHOD = "${params.IOS_EXPORT_METHOD ?: ''}"
        IOS_SIGNING_STYLE = "${params.IOS_SIGNING_STYLE ?: ''}"
        IOS_PROFILE_NAME = "${params.IOS_PROFILE_NAME ?: ''}"
        IOS_CODE_SIGN_IDENTITY = "${params.IOS_CODE_SIGN_IDENTITY ?: ''}"
        IOS_RELEASE_SIGNING = "${params.IOS_RELEASE_SIGNING ?: ''}"
        IOS_SCHEME = "${params.IOS_SCHEME ?: 'Runner'}"
        PYTHONDONTWRITEBYTECODE = '1'
    }
    stages {
        stage('Validate Job Settings') {
            steps {
                script {
                    if (!params.containsKey('DART_DEFINES') && !params.containsKey('DART_DEFINE_FILE')) {
                        error('Add a DART_DEFINES text parameter or a DART_DEFINE_FILE string parameter to the job. Use {} for no inline defines.')
                    }
                    if (!(params.BUILD_MODE in ['debug', 'release'])) { error('Configure BUILD_MODE') }
                    if (!(params.PLATFORM in ['web', 'android', 'ios', 'all'])) { error('Configure PLATFORM') }
                    if (!(params.APP_BRANCH ==~ /[A-Za-z0-9_][A-Za-z0-9_.\/-]*/) ||
                        (params.APP_BRANCH.startsWith('refs/') && !params.APP_BRANCH.startsWith('refs/heads/')) ||
                        params.APP_BRANCH.contains('..') || params.APP_BRANCH.contains('//') ||
                        params.APP_BRANCH.endsWith('/') || params.APP_BRANCH.endsWith('.') ||
                        params.APP_BRANCH.tokenize('/').any { it.startsWith('.') || it.endsWith('.lock') }) {
                        error('APP_BRANCH must be one literal branch name')
                    }
                    if (!(params.APP_REPOSITORY_URL ==~ /https:\/\/[A-Za-z0-9.-]+(?::[0-9]+)?\/[A-Za-z0-9_.\/-]+/) &&
                        !(params.APP_REPOSITORY_URL ==~ /[A-Za-z0-9._-]+@[A-Za-z0-9.-]+:[A-Za-z0-9_.\/-]+/) &&
                        !(params.APP_REPOSITORY_URL ==~ /ssh:\/\/[A-Za-z0-9._-]+@[A-Za-z0-9.-]+(?::[0-9]+)?\/[A-Za-z0-9_.\/-]+/)) {
                        error('Configure a Git HTTPS/SSH URL without embedded secrets')
                    }
                    def directory = params.FLUTTER_PROJECT_DIR ?: '.'
                    if (directory != '.' && (!(directory ==~ /[A-Za-z0-9_. \/-]+/) ||
                        directory != directory.trim() || directory.split('/', -1).any { it in ['', '.', '..'] })) {
                        error('FLUTTER_PROJECT_DIR must be . or a repository-relative directory without traversal')
                    }
                    def defineFile = params.DART_DEFINE_FILE ?: ''
                    if (defineFile && (!(defineFile ==~ /[A-Za-z0-9_. \/-]+/) ||
                        defineFile != defineFile.trim() || defineFile.split('/', -1).any { it in ['', '.', '..'] })) {
                        error('DART_DEFINE_FILE must be a file path relative to the Flutter project')
                    }
                    if (params.PLATFORM in ['android', 'all'] && !params.ANDROID_APPLICATION_ID?.trim()) { error('Configure ANDROID_APPLICATION_ID') }
                    if (params.PLATFORM in ['ios', 'all'] && !params.IOS_BUNDLE_ID?.trim()) { error('Configure IOS_BUNDLE_ID') }
                    for (key in ['APP_CREDENTIALS_ID', 'ANDROID_KEYSTORE_CREDENTIAL_ID', 'ANDROID_STORE_PASSWORD_CREDENTIAL_ID', 'ANDROID_KEY_ALIAS_CREDENTIAL_ID', 'ANDROID_KEY_PASSWORD_CREDENTIAL_ID', 'IOS_P12_CREDENTIAL_ID', 'IOS_PASSWORD_CREDENTIAL_ID', 'IOS_PROFILE_CREDENTIAL_ID']) {
                        if (!((params[key] ?: '') ==~ /[A-Za-z0-9_.-]*/)) { error("Invalid ${key}") }
                    }
                    def counterLabel = params.COUNTER_AGENT_LABEL ?: 'flutter-counter'
                    def labels = [LINUX_AGENT_LABEL: params.LINUX_AGENT_LABEL ?: '',
                                  MACOS_AGENT_LABEL: params.MACOS_AGENT_LABEL ?: '',
                                  COUNTER_AGENT_LABEL: counterLabel]
                    for (key in ['LINUX_AGENT_LABEL', 'MACOS_AGENT_LABEL', 'COUNTER_AGENT_LABEL']) {
                        def value = labels[key]
                        if (value in ['built-in', 'master'] || (value && !(value ==~ /[A-Za-z0-9][A-Za-z0-9_.-]{0,79}/))) {
                            error("Configure ${key} with one literal agent label outside the controller")
                        }
                    }
                    if (params.PLATFORM != 'ios' && (!labels.LINUX_AGENT_LABEL || labels.LINUX_AGENT_LABEL == counterLabel)) {
                        error('Configure LINUX_AGENT_LABEL with a worker separate from the counter agent')
                    }
                    if (params.PLATFORM in ['ios', 'all'] && (!labels.MACOS_AGENT_LABEL || labels.MACOS_AGENT_LABEL == counterLabel)) {
                        error('Configure MACOS_AGENT_LABEL with a worker separate from the counter agent')
                    }
                    if ((params.FLUTTER_IMAGE || params.PLATFORM != 'ios') && !((params.FLUTTER_IMAGE ?: '') ==~ /[A-Za-z0-9][A-Za-z0-9_.:\/@-]*/)) {
                        error('Configure FLUTTER_IMAGE')
                    }
                }
            }
        }
        stage('Reserve Build Numbers') {
            agent { label "${params.COUNTER_AGENT_LABEL ?: 'flutter-counter'}" }
            steps {
                script {
                    if (!env.NODE_NAME || env.NODE_NAME in ['built-in', 'master']) {
                        error('Reserve build numbers on a dedicated trusted counter agent')
                    }
                }
                dir('ci-counter-tools') {
                    deleteDir()
                    script {
                        def revision = checkout(changelog: false, poll: false, scm: scm)
                        env.CI_COMMIT = revision.GIT_COMMIT
                        env.CI_COUNTER_NODE = env.NODE_NAME
                        def reservationToken = ensureReservationIdentity()
                        withEnv(["CI_SELECTED_PLATFORM=${params.PLATFORM}",
                                 "CI_RESERVATION_TOKEN=${reservationToken}",
                                 "CI_APP_REPOSITORY=${params.APP_REPOSITORY_URL}"]) {
                            def reservations = sh(returnStdout: true, script: '''
                                set -eu
                                python3 scripts/reserve_builds.py
                            ''').trim()
                            for (line in reservations.split('\n')) {
                                def pair = line.split('=', 2)
                                if (pair.size() != 2 || !(pair[0] in ['WEB_BUILD_NUMBER', 'ANDROID_BUILD_NUMBER', 'IOS_BUILD_NUMBER']) ||
                                    !(pair[1] ==~ /[1-9][0-9]{0,9}/)) { error('Invalid build-number reservation') }
                                env."${pair[0]}" = pair[1]
                                echo "Reserved ${pair[0]}=${pair[1]}"
                            }
                        }
                    }
                }
            }
        }
        stage('Linux Builds') {
            when { beforeAgent true; expression { params.PLATFORM in ['web', 'android', 'all'] } }
            agent { label "${params.LINUX_AGENT_LABEL}" }
            stages {
                stage('Checkout Linux') { steps { script { checkoutSources() } } }
                stage('Validate App Configuration') {
                    steps { script {
                        linuxWorker('build', 'validate')
                        withEnv(uploadEnvironment()) { linuxWorker('upload', 'validate') }
                    } }
                }
                stage('Analyze and Test') { steps { script { linuxWorker('build', 'quality') } } }
                stage('Web') {
                    when { expression { params.PLATFORM in ['web', 'all'] } }
                    steps { script { linuxWorker('build', 'build', 'web'); archiveOutput('web') } }
                }
                stage('Push Web Image') {
                    when { expression { params.PLATFORM in ['web', 'all'] && (params.WEB_UPLOAD_DESTINATION ?: 'none') == 'acr' } }
                    steps { script { uploadArtifact('web') } }
                }
                stage('Android') {
                    when { expression { params.PLATFORM in ['android', 'all'] } }
                    steps {
                        script {
                            if (params.BUILD_MODE == 'release' && params.ANDROID_RELEASE_SIGNING == 'jenkins') {
                                for (key in ['ANDROID_KEYSTORE_CREDENTIAL_ID', 'ANDROID_STORE_PASSWORD_CREDENTIAL_ID', 'ANDROID_KEY_ALIAS_CREDENTIAL_ID', 'ANDROID_KEY_PASSWORD_CREDENTIAL_ID']) {
                                    if (!params[key]) { error("Configure ${key}") }
                                }
                                withCredentials([
                                    file(credentialsId: params.ANDROID_KEYSTORE_CREDENTIAL_ID, variable: 'ANDROID_KEYSTORE_FILE'),
                                    string(credentialsId: params.ANDROID_STORE_PASSWORD_CREDENTIAL_ID, variable: 'ANDROID_STORE_PASSWORD'),
                                    string(credentialsId: params.ANDROID_KEY_ALIAS_CREDENTIAL_ID, variable: 'ANDROID_KEY_ALIAS'),
                                    string(credentialsId: params.ANDROID_KEY_PASSWORD_CREDENTIAL_ID, variable: 'ANDROID_KEY_PASSWORD')
                                ]) { linuxWorker('build', 'build', 'android') }
                            } else { linuxWorker('build', 'build', 'android') }
                            archiveOutput('android')
                        }
                    }
                }
                stage('Upload Android') {
                    when { expression { params.PLATFORM in ['android', 'all'] && (params.ANDROID_UPLOAD_DESTINATION ?: 'none') != 'none' } }
                    steps { script { uploadArtifact('android') } }
                }
            }
        }
        stage('iOS Build') {
            when { beforeAgent true; expression { params.PLATFORM in ['ios', 'all'] } }
            agent { label "${params.MACOS_AGENT_LABEL}" }
            environment { LANG = 'en_US.UTF-8'; LC_ALL = 'en_US.UTF-8' }
            stages {
                stage('Checkout macOS') { steps { script { checkoutSources() } } }
                stage('Validate and Test iOS') {
                    steps {
                        script {
                            withEnv(uploadEnvironment()) {
                                sh 'python3 "$CI_ROOT/scripts/upload.py" validate'
                            }
                        }
                        sh '''
                            set +x
                            set -eu
                            export BUNDLE_GEMFILE="$CI_ROOT/scripts/ios/Gemfile"
                            bundle check || bundle install
                            DART_DEFINES=$(cat "$CI_DART_DEFINES_INPUT")
                            export DART_DEFINES
                            python3 "$CI_ROOT/scripts/build.py" validate --project "$WORKSPACE/app"
                            python3 "$CI_ROOT/scripts/build.py" quality --project "$WORKSPACE/app"
                        '''
                    }
                }
                stage('Build iOS Artifact') {
                    steps {
                        script {
                            def command = '''
                                set +x
                                set -eu
                                export BUNDLE_GEMFILE="$CI_ROOT/scripts/ios/Gemfile"
                                export CI_APP_BUILD_NUMBER="$IOS_BUILD_NUMBER"
                                DART_DEFINES=$(cat "$CI_DART_DEFINES_INPUT")
                                export DART_DEFINES
                                python3 "$CI_ROOT/scripts/build.py" build --project "$WORKSPACE/app" --platform ios --no-pub
                            '''
                            if (params.BUILD_MODE == 'release' && params.IOS_RELEASE_SIGNING == 'jenkins') {
                                for (key in ['IOS_P12_CREDENTIAL_ID', 'IOS_PASSWORD_CREDENTIAL_ID', 'IOS_PROFILE_CREDENTIAL_ID']) {
                                    if (!params[key]) { error("Configure ${key}") }
                                }
                                withCredentials([
                                    file(credentialsId: params.IOS_P12_CREDENTIAL_ID, variable: 'IOS_P12_FILE'),
                                    string(credentialsId: params.IOS_PASSWORD_CREDENTIAL_ID, variable: 'IOS_P12_PASSWORD'),
                                    file(credentialsId: params.IOS_PROFILE_CREDENTIAL_ID, variable: 'IOS_PROFILE_FILE')
                                ]) { sh command }
                            } else { sh command }
                            archiveOutput('ios')
                        }
                    }
                }
                stage('Upload iOS') {
                    when { expression { (params.IOS_UPLOAD_DESTINATION ?: 'none') != 'none' } }
                    steps { script { uploadArtifact('ios') } }
                }
            }
        }
    }
    post {
        success { echo "Built app commit ${env.APP_COMMIT}: ${params.BUILD_MODE}/${params.PLATFORM}" }
        failure { echo 'Central build failed; inspect the stage error.' }
    }
}
