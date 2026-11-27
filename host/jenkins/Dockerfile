ARG JENKINS_BASE_IMAGE=jenkins/jenkins:2.568.3-jdk21
FROM ${JENKINS_BASE_IMAGE}

USER root
# The controller retrieves the central Jenkinsfile from Git.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git \
    && rm -rf /var/lib/apt/lists/*

COPY --chown=jenkins:jenkins plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --latest=false --plugin-file /usr/share/jenkins/ref/plugins.txt
# Never run the controller as root at runtime.
USER jenkins
