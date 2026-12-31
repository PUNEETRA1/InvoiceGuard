
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 40, unit: 'MINUTES')
    }

    environment {
        IMAGE_TAG = "${BUILD_NUMBER}"
        PYTHON_EXE = 'C:\\Users\\Admin\\AppData\\Local\\Python\\pythoncore-3.15-64\\python.exe'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Python Setup') {
            steps {
                powershell '''
                    if (!(Test-Path ".venv\\Scripts\\python.exe")) {
                        & $env:PYTHON_EXE -m venv .venv
                    }

                    & ".venv\\Scripts\\python.exe" -m pip install --upgrade pip
                    & ".venv\\Scripts\\python.exe" -m pip install -r backend\\requirements.txt

                    if ($LASTEXITCODE -ne 0) {
                        exit $LASTEXITCODE
                    }
                '''
            }
        }

        stage('Backend Tests') {
            steps {
                powershell '''
                    & ".venv\\Scripts\\python.exe" -m pytest -v --tb=short backend

                    if ($LASTEXITCODE -ne 0) {
                        exit $LASTEXITCODE
                    }
                '''
            }
        }

        stage('Docker Build') {
            steps {
                powershell '''
                    docker version
                    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

                    docker build -t invoiceguard-backend:$env:IMAGE_TAG -t invoiceguard-backend:latest ./backend
                    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

                    docker build -t invoiceguard-frontend:$env:IMAGE_TAG -t invoiceguard-frontend:latest ./frontend
                    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
                '''
            }
        }

        stage('Verify Docker Images') {
            steps {
                powershell '''
                    docker image inspect invoiceguard-backend:latest
                    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

                    docker image inspect invoiceguard-frontend:latest
                    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

                    docker images
                '''
            }
        }
    }

    post {
        success {
            echo 'InvoiceGuard pipeline completed successfully.'

            slackSend(
                channel: '#invoiceguard',
                color: 'good',
                message: """
SUCCESS: InvoiceGuard Pipeline

Build Number: #${BUILD_NUMBER}
Status: SUCCESS
Backend Tests: PASSED
Docker Images: BUILT LOCALLY

Jenkins Build URL: ${BUILD_URL}
"""
            )
        }

        failure {
            echo 'InvoiceGuard pipeline failed. Check the console output.'

            slackSend(
                channel: '#invoiceguard',
                color: 'danger',
                message: """
FAILURE: InvoiceGuard Pipeline

Build Number: #${BUILD_NUMBER}
Status: FAILED

Please check the Jenkins Console Output.

Jenkins Build URL: ${BUILD_URL}
"""
            )
        }

        always {
            echo 'InvoiceGuard pipeline execution finished.'
        }
    }
}
