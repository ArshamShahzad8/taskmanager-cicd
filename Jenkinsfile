// =====================================================================
//  CSC336 - Assignment 3 : CI/CD Pipeline for "Task Manager" (Flask + MySQL)
//  Plugins used: Git, Pipeline, Docker Pipeline, GitHub, JUnit,
//                Email Extension (emailext)
// =====================================================================
pipeline {
    agent any

    // Run automatically whenever GitHub sends a push webhook
    triggers {
        githubPush()
    }

    environment {
        // ---- change these to your own values ----
        GIT_REPO      = 'https://github.com/YOUR_GITHUB_USERNAME/taskmanager-cicd.git'
        GIT_BRANCH    = 'main'
        NOTIFY_EMAIL  = 'your.email@gmail.com'
        // -----------------------------------------
        APP_IMAGE      = 'taskmanager-app'
        TEST_IMAGE     = 'taskmanager-selenium'
        APP_CONTAINER  = 'taskmanager-app'
        DB_CONTAINER   = 'taskmanager-db'
        DOCKER_NETWORK = 'taskmanager-net'
        APP_PORT       = '5000'
        DB_NAME        = 'taskdb'
        DB_USER        = 'taskuser'
        DB_PASSWORD    = 'taskpass'
        DB_ROOT_PASS   = 'rootpass'
    }

    options {
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '15'))
        timeout(time: 30, unit: 'MINUTES')
    }

    stages {

        // ------------------------------------------------------------
        // STAGE 1 : CODE LINTING
        // ------------------------------------------------------------
        stage('Stage 1: Code Linting') {
            steps {
                echo 'Fetching source code from GitHub...'
                git branch: "${GIT_BRANCH}", url: "${GIT_REPO}"

                script {
                    sh 'mkdir -p lint-reports'
                    // Run flake8 inside a throw-away Python container (Docker Pipeline plugin)
                    docker.image('python:3.11-slim').inside('-e HOME=/tmp') {
                        sh 'pip install --quiet --user flake8'
                        def lintStatus = sh(
                            script: 'python -m flake8 app selenium-tests --tee ' +
                                    '--output-file=lint-reports/flake8-report.txt',
                            returnStatus: true
                        )
                        sh '''
                            echo "========== LINT SUMMARY =========="
                            echo "Total issues found: $(wc -l < lint-reports/flake8-report.txt)"
                        '''
                        if (lintStatus != 0) {
                            error('Code linting failed - see lint-reports/flake8-report.txt')
                        }
                        echo 'Linting passed: no syntax errors or style violations found.'
                    }
                }
            }
            post {
                always {
                    archiveArtifacts artifacts: 'lint-reports/*.txt', allowEmptyArchive: true
                }
            }
        }

        // ------------------------------------------------------------
        // STAGE 2 : CODE BUILD
        // ------------------------------------------------------------
        stage('Stage 2: Code Build') {
            steps {
                script {
                    docker.image('python:3.11-slim').inside('-e HOME=/tmp') {
                        sh '''
                            echo "Installing application dependencies..."
                            pip install --quiet --user -r app/requirements.txt

                            echo "Compiling Python sources..."
                            python -m compileall -q app

                            echo "Verifying the application module imports correctly..."
                            cd app && python -c "import app; print('Build OK - Flask app:', app.app.name)"
                        '''
                    }
                }
            }
        }

        // ------------------------------------------------------------
        // STAGE 3 : CONTAINERIZED DEPLOYMENT
        // ------------------------------------------------------------
        stage('Stage 3: Containerized Deployment') {
            steps {
                script {
                    echo 'Building Docker image of the web application...'
                    def appImage = docker.build("${APP_IMAGE}:${BUILD_NUMBER}", 'app')
                    appImage.tag('latest')

                    sh '''
                        echo "Removing old containers (if any)..."
                        docker rm -f ${APP_CONTAINER} ${DB_CONTAINER} || true

                        echo "Creating Docker network for app <-> DB communication..."
                        docker network inspect ${DOCKER_NETWORK} >/dev/null 2>&1 || \
                            docker network create ${DOCKER_NETWORK}

                        echo "Starting MySQL Database Server container..."
                        docker run -d --name ${DB_CONTAINER} \
                            --network ${DOCKER_NETWORK} \
                            -e MYSQL_ROOT_PASSWORD=${DB_ROOT_PASS} \
                            -e MYSQL_DATABASE=${DB_NAME} \
                            -e MYSQL_USER=${DB_USER} \
                            -e MYSQL_PASSWORD=${DB_PASSWORD} \
                            -v taskmanager-db-data:/var/lib/mysql \
                            mysql:8.0

                        echo "Starting web application container..."
                        docker run -d --name ${APP_CONTAINER} \
                            --network ${DOCKER_NETWORK} \
                            -p ${APP_PORT}:5000 \
                            -e DB_HOST=${DB_CONTAINER} \
                            -e DB_NAME=${DB_NAME} \
                            -e DB_USER=${DB_USER} \
                            -e DB_PASSWORD=${DB_PASSWORD} \
                            ${APP_IMAGE}:${BUILD_NUMBER}

                        echo "Waiting for the application and database to become ready..."
                        for i in $(seq 1 40); do
                            if curl -sf http://localhost:${APP_PORT}/health; then
                                echo ""
                                echo "Application is UP on port ${APP_PORT} and connected to MySQL."
                                exit 0
                            fi
                            echo "  attempt $i/40 - not ready yet"
                            sleep 3
                        done
                        echo "Application failed to start. Container logs:"
                        docker logs ${APP_CONTAINER}
                        exit 1
                    '''
                    sh 'docker ps --filter "name=taskmanager"'
                }
            }
        }

        // ------------------------------------------------------------
        // STAGE 4 : CONTAINERIZED SELENIUM TESTING
        // ------------------------------------------------------------
        stage('Stage 4: Containerized Selenium Testing') {
            steps {
                script {
                    echo 'Building Selenium test image...'
                    docker.build("${TEST_IMAGE}:${BUILD_NUMBER}", 'selenium-tests')

                    sh 'rm -rf test-reports && mkdir -p test-reports'

                    def testStatus = sh(
                        script: """
                            docker run --rm \
                                --network ${DOCKER_NETWORK} \
                                --shm-size=1g \
                                -u \$(id -u):\$(id -g) \
                                -e APP_URL=http://${APP_CONTAINER}:5000 \
                                -v ${WORKSPACE}/test-reports:/reports \
                                ${TEST_IMAGE}:${BUILD_NUMBER}
                        """,
                        returnStatus: true
                    )
                    echo "Selenium test container exited with code ${testStatus}"
                    if (testStatus != 0) {
                        currentBuild.result = 'FAILURE'
                        echo 'One or more Selenium tests FAILED.'
                    }
                }
            }
            post {
                always {
                    // Publish results in Jenkins and keep them as build artifacts
                    junit allowEmptyResults: true, testResults: 'test-reports/report.xml'
                    archiveArtifacts artifacts: 'test-reports/report.xml', allowEmptyArchive: true
                }
            }
        }
    }

    // ------------------------------------------------------------
    // STAGE 5 : EMAIL NOTIFICATION (runs for success AND failure)
    // ------------------------------------------------------------
    post {
        always {
            script {
                // If the pipeline failed before testing, create a report so an
                // attachment is still sent with the failure e-mail.
                if (!fileExists('test-reports/report.xml')) {
                    sh '''
                        mkdir -p test-reports
                        cat > test-reports/report.xml <<EOF
<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="selenium-tests" tests="1" errors="1" failures="0" skipped="0">
<testcase classname="pipeline" name="selenium_tests_not_executed">
<error message="Pipeline failed before the Selenium testing stage. Build ${BUILD_NUMBER}."/>
</testcase></testsuite></testsuites>
EOF
                    '''
                }

                def status = currentBuild.currentResult
                emailext(
                    to: "${NOTIFY_EMAIL}",
                    subject: "[Jenkins] ${env.JOB_NAME} - Build #${env.BUILD_NUMBER} - ${status}",
                    mimeType: 'text/html',
                    attachmentsPattern: 'test-reports/report.xml',
                    body: """
                        <h2>Jenkins CI/CD Pipeline Report</h2>
                        <table border="1" cellpadding="6" cellspacing="0">
                          <tr><td><b>Job</b></td><td>${env.JOB_NAME}</td></tr>
                          <tr><td><b>Build Number</b></td><td>${env.BUILD_NUMBER}</td></tr>
                          <tr><td><b>Status</b></td><td><b>${status}</b></td></tr>
                          <tr><td><b>Build URL</b></td><td><a href="${env.BUILD_URL}">${env.BUILD_URL}</a></td></tr>
                          <tr><td><b>Duration</b></td><td>${currentBuild.durationString}</td></tr>
                        </table>
                        <p>The Selenium test execution report (<b>report.xml</b>, JUnit XML format)
                        is attached to this e-mail.</p>
                    """
                )
            }
        }
    }
}
