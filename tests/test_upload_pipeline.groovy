// Run from the repository root with: groovy tests/test_upload_pipeline.groovy
// Parses the real Jenkinsfile and executes its upload helper with Jenkins steps stubbed.
def source = new File('Jenkinsfile').getText('UTF-8')
int cases = 0
['android': ['firebase', 'google', 'none'], 'ios': ['firebase', 'appstore', 'none']].each { platform, destinations ->
    destinations.each { destination ->
        ['success', 'install', 'verify', 'begin', 'upload', 'finish'].each { failAt ->
            def events = []
            boolean bound = false
            boolean locked = false
            boolean onCounter = false
            def resources = []
            def parameters = [("${platform.toUpperCase()}_UPLOAD_DESTINATION".toString()): destination,
                              FIREBASE_CREDENTIALS_ID: 'firebase-id', GOOGLE_PLAY_CREDENTIALS_ID: 'play-id',
                              APPSTORE_API_KEY_CREDENTIALS_ID: 'apple-id', ANDROID_APPLICATION_ID: 'com.example.shared',
                              IOS_BUNDLE_ID: 'com.example.shared', COUNTER_AGENT_LABEL: 'counter', PLATFORM: platform]
            def runtime = [CI_COMMIT: 'a' * 40, CI_COUNTER_NODE: 'counter-agent', NODE_NAME: 'worker', CI_ROOT: '/worker/ci-platform']
            def binding = new Binding([params: parameters, env: runtime, scm: [fixture: true]])
            binding.setVariable('sh', { String command ->
                if (runtime.CI_ACTION == 'prepare' || command.contains('bundle check || bundle install')) {
                    assert !bound && !locked && !onCounter
                    assert command.contains(platform == 'android' ? 'scripts/linux-worker.sh' : 'scripts/upload')
                    events << 'install'
                    if (failAt == 'install') { throw new IllegalStateException('install fixture failure') }
                } else if (runtime.CI_ACTION == 'verify' || command.contains(' verify --project')) {
                    assert !bound && !locked && !onCounter
                    events << 'verify'
                    if (failAt == 'verify') { throw new IllegalStateException('verify fixture failure') }
                } else if (command.contains('publication_guard.py')) {
                    assert !bound && locked && onCounter
                    def action = runtime.CI_PUBLISH_ACTION
                    assert action in ['begin', 'finish']
                    assert runtime.CI_PUBLISH_PLATFORM == platform
                    if (action == 'finish') { assert events.last() == 'unbind' }
                    events << action
                    if (failAt == action) { throw new IllegalStateException("${action} fixture failure") }
                } else if (command.contains('git checkout --detach')) {
                    assert onCounter && !bound && command.contains('$CI_COMMIT')
                } else {
                    assert bound && locked && !onCounter
                    assert runtime.CI_PUBLICATION_ALLOWED == 'true'
                    assert runtime.CI_ROOT == '/worker/ci-platform'
                    assert command.contains(platform == 'android' ? 'scripts/linux-worker.sh' : 'scripts/upload.py')
                    events << 'upload'
                    if (failAt == 'upload') { throw new IllegalStateException('upload fixture failure') }
                }
            })
            binding.setVariable('withEnv', { values, Closure body ->
                def previous = new LinkedHashMap(runtime)
                values.each { assignment ->
                    def pair = assignment.split('=', 2)
                    runtime[pair[0]] = pair[1]
                }
                try { body.call() } finally { runtime.clear(); runtime.putAll(previous) }
            })
            binding.setVariable('file', { Map values -> values })
            binding.setVariable('withCredentials', { values, Closure body ->
                assert events == ['install', 'verify', 'lock', 'begin'] && locked && !onCounter
                def expected = destination == 'firebase' ? ['firebase-id', 'FIREBASE_CREDENTIALS_FILE'] :
                               destination == 'google' ? ['play-id', 'GOOGLE_PLAY_CREDENTIALS_FILE'] :
                               ['apple-id', 'APPSTORE_API_KEY_FILE']
                assert values == [[credentialsId: expected[0], variable: expected[1]]]
                events << 'bind'
                bound = true
                try { body.call() } finally { bound = false; events << 'unbind' }
            })
            binding.setVariable('lock', { Map options, Closure body ->
                assert !bound && !onCounter && events == ['install', 'verify']
                assert options.resource == "flutter-publish-${platform}-com.example.shared"
                resources << options.resource
                locked = true
                events << 'lock'
                try { body.call() } finally { locked = false }
            })
            binding.setVariable('node', { String label, Closure body ->
                assert label == 'counter' && locked && !bound
                def previousNode = runtime.NODE_NAME
                runtime.NODE_NAME = 'counter-agent'
                onCounter = true
                try { body.call() } finally { onCounter = false; runtime.NODE_NAME = previousNode }
            })
            binding.setVariable('dir', { String path, Closure body ->
                assert path == 'ci-publication-tools' && onCounter
                body.call()
            })
            binding.setVariable('deleteDir', { -> assert onCounter })
            binding.setVariable('checkout', { Map options ->
                assert onCounter && options.poll == false && options.changelog == false
            })
            binding.setVariable('error', { message -> throw new IllegalStateException(message) })
            def pipeline = new GroovyShell(binding).parse(source)
            boolean failed = false
            try { pipeline.uploadArtifact(platform) } catch (IllegalStateException failure) {
                assert failAt != 'success' && failure.message == "${failAt} fixture failure"
                failed = true
            }
            assert !bound && !locked && !onCounter
            assert runtime.CI_ROOT == '/worker/ci-platform' && runtime.NODE_NAME == 'worker'
            if (destination == 'none') {
                assert events.empty && resources.empty && !failed
            } else if (failAt == 'install') {
                assert events == ['install'] && resources.empty && failed
            } else if (failAt == 'verify') {
                assert events == ['install', 'verify'] && resources.empty && failed
            } else if (failAt == 'begin') {
                assert events == ['install', 'verify', 'lock', 'begin'] && failed
            } else if (failAt == 'upload') {
                assert events == ['install', 'verify', 'lock', 'begin', 'bind', 'upload', 'unbind'] && failed
            } else {
                assert events == ['install', 'verify', 'lock', 'begin', 'bind', 'upload', 'unbind', 'finish']
                assert failed == (failAt == 'finish')
            }
            cases++
        }
    }
}
println "Jenkins ordered native upload helper: ${cases} cases passed (Jenkins steps stubbed)."

// A shared native identity locks across Dart define, job and provider choices.
def nativeResources = []
def nativeParameters = [ANDROID_APPLICATION_ID: 'com.example.app', IOS_BUNDLE_ID: 'com.example.app']
def orderingBinding = new Binding([params: nativeParameters])
orderingBinding.setVariable('lock', { Map options, Closure body -> nativeResources << options.resource; body.call() })
orderingBinding.setVariable('publicationState', { String action, String platform -> })
orderingBinding.setVariable('error', { message -> throw new IllegalStateException(message) })
def orderingPipeline = new GroovyShell(orderingBinding).parse(source)
// Override the actual method for this resource-scoping-only check.
orderingPipeline.metaClass.publicationState = { String action, String platform -> }
orderingPipeline.orderedNativeUpload('android') { }
nativeParameters.DART_DEFINES = '{"region":"west"}'
orderingPipeline.orderedNativeUpload('android') { }
orderingPipeline.orderedNativeUpload('ios') { }
assert nativeResources == ['flutter-publish-android-com.example.app', 'flutter-publish-android-com.example.app',
                           'flutter-publish-ios-com.example.app']

int archiveCases = 0
[['android', 'release', 'apk', 'app.apk'],
 ['android', 'debug', 'aab', 'app.aab'],
 ['android', 'release', null, 'app.aab'],
 ['android', 'debug', null, 'app.apk'],
 ['ios', 'release', 'apk', 'app.ipa']].each { platform, mode, artifactType, expected ->
    def archived = []
    def parameters = [BUILD_MODE: mode, ANDROID_ARTIFACT_TYPE: artifactType]
    def binding = new Binding([params: parameters])
    def output = "app/build/ci/${mode}/${platform}".toString()
    boolean verified = false
    binding.setVariable('withEnv', { values, Closure body ->
        assert values.collect { it.toString() } == ["CI_ARCHIVE_OUTPUT=${output}", "CI_ARCHIVE_ARTIFACT=${expected}"]*.toString()
        body.call()
    })
    binding.setVariable('sh', { String command ->
        assert command.contains('build_metadata.py" verify-archive')
        verified = true
    })
    binding.setVariable('archiveArtifacts', { Map options ->
        assert verified && options.allowEmptyArchive == false && options.followSymlinks == false
        archived << options.artifacts.toString()
    })
    def pipeline = new GroovyShell(binding).parse(source)
    pipeline.archiveOutput(platform)
    assert archived == ["${output}/${expected}", "${output}/BUILD.json"]*.toString()
    archived.clear()
    binding.setVariable('sh', { String command -> throw new IllegalStateException('preflight failed') })
    try {
        pipeline.archiveOutput(platform)
        assert false : 'Archive should fail when checksum validation fails'
    } catch (IllegalStateException failure) {
        assert failure.message == 'preflight failed' && archived.empty
    }
    archiveCases++
}
println "Jenkins artifact archives: ${archiveCases} cases passed (Jenkins steps stubbed)."

['none', 'acr'].each { destination ->
    def events = []
    def bound = false
    def binding = new Binding([params: [WEB_UPLOAD_DESTINATION: destination,
                                      ACR_CREDENTIALS_ID: 'acr-push', APP_REPOSITORY_URL: 'https://example.invalid/app.git',
                                      BUILD_MODE: 'release', FLUTTER_PROJECT_DIR: 'apps/web']])
    binding.setVariable('withEnv', { values, Closure body ->
        assert values.contains('ACR_CREDENTIALS_ID=acr-push')
        body.call()
    })
    binding.setVariable('usernamePassword', { Map values -> values })
    binding.setVariable('withCredentials', { values, Closure body ->
        assert values == [[credentialsId: 'acr-push', usernameVariable: 'ACR_USERNAME', passwordVariable: 'ACR_PASSWORD']]
        bound = true
        events << 'bind'
        try { body.call() } finally { bound = false }
    })
    binding.setVariable('sh', { String command ->
        assert bound && command.contains('set +x') && command.contains('scripts/web_image.py')
        assert !command.contains('bundle') && !command.contains('$ACR_PASSWORD')
        events << 'publish'
    })
    binding.setVariable('error', { message -> throw new IllegalStateException(message) })
    binding.setVariable('fileExists', { path -> path == 'app/apps/web/build/ci/release/web/IMAGE.json' })
    binding.setVariable('archiveArtifacts', { Map options ->
        assert !bound
        assert options.artifacts == 'app/apps/web/build/ci/release/web/IMAGE.json'
        assert options.allowEmptyArchive == false
        events << 'archive'
    })
    new GroovyShell(binding).parse(source).uploadArtifact('web')
    assert !bound
    assert events == (destination == 'none' ? [] : ['bind', 'publish', 'archive'])
}
println 'Jenkins Web image helper: 2 cases passed (Jenkins steps stubbed).'

// Reservation identity is persisted in run env. It must not follow a reused URL,
// copied workspace, global env value, or copied env from a different Jenkins run.
def tokenOne = '11111111-1111-4111-8111-111111111111'
def tokenTwo = '22222222-2222-4222-8222-222222222222'
def runEnv = [JOB_NAME: 'App Staging', BUILD_URL: 'https://ci/job/App/1/']
def runMetadata = [startTimeInMillis: 1000L, number: 1]
def generationCount = 0
def identityBinding = new Binding([env: runEnv, currentBuild: runMetadata])
identityBinding.setVariable('sh', { Map options ->
    assert options.returnStdout && options.script.contains('uuid.uuid4()')
    generationCount++
    (generationCount == 1 ? tokenOne : tokenTwo) + '\n'
})
identityBinding.setVariable('error', { message -> throw new IllegalStateException(message) })
def identityPipeline = new GroovyShell(identityBinding).parse(source)
assert identityPipeline.ensureReservationIdentity() == tokenOne
assert runEnv.CI_RESERVATION_TOKEN == tokenOne
assert runEnv.CI_RESERVATION_OWNER == '1000:1:App Staging'
// Resuming the same run reuses its saved token without another shell call.
assert identityPipeline.ensureReservationIdentity() == tokenOne
assert generationCount == 1
// A replay or recreated job can inherit env and the same URL, but is a new run.
runMetadata.startTimeInMillis = 2000L
assert identityPipeline.ensureReservationIdentity() == tokenTwo
assert runEnv.CI_RESERVATION_OWNER == '2000:1:App Staging'
assert runEnv.CI_RESERVATION_TOKEN == tokenTwo
assert generationCount == 2
// Corrupt identity owned by this run fails closed rather than consuming again.
runEnv.CI_RESERVATION_TOKEN = 'not-a-uuid'
def rejectedInvalidToken = false
try { identityPipeline.ensureReservationIdentity() } catch (IllegalStateException failure) {
    assert failure.message.contains('Invalid persisted reservation identity')
    rejectedInvalidToken = true
}
assert rejectedInvalidToken && generationCount == 2
// Even a UUID-looking ambient/global value without this run's owner is discarded.
runEnv.remove('CI_RESERVATION_OWNER')
runEnv.CI_RESERVATION_TOKEN = tokenOne
assert identityPipeline.ensureReservationIdentity() == tokenTwo
assert runEnv.CI_RESERVATION_OWNER == '2000:1:App Staging'
assert generationCount == 3
println 'Jenkins reservation identity: 5 scenarios passed (Jenkins steps stubbed).'
