```groovy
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
                echo 'GitHub checkout completed.'
            }
        }

        stage('Python Setup') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    if (!(Test-Path ".venv\\Scripts\\python.exe")) {
                        & $env:PYTHON_EXE -m venv .venv
                    }

                    & .venv\\Scripts\\python.exe -m pip install --upgrade pip
                    & .venv\\Scripts\\python.exe -m pip install -r backend\\requirements.txt

                    if ($LASTEXITCODE -ne 0) {
                        throw "Python setup failed"
                    }

                    Write-Host "Python setup completed."
                '''
            }
        }

        stage('Backend Tests') {
            steps {
                powershell '''
                    & .venv\\Scripts\\python.exe -m pytest -v --tb=short backend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Backend tests failed"
                    }

                    Write-Host "All backend tests passed."
                '''
            }
        }

        stage('Docker Build') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    docker version

                    if ($LASTEXITCODE -ne 0) {
                        throw "Docker Desktop is not available"
                    }

                    Write-Host "Building backend image..."

                    docker build -t invoiceguard-backend:$env:IMAGE_TAG -t invoiceguard-backend:latest ./backend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Backend Docker image build failed"
                    }

                    Write-Host "Building frontend image..."

                    docker build -t invoiceguard-frontend:$env:IMAGE_TAG -t invoiceguard-frontend:latest ./frontend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Frontend Docker image build failed"
                    }

                    Write-Host "Both Docker images built successfully."

                    docker images invoiceguard-backend
                    docker images invoiceguard-frontend
                '''
            }
        }

        stage('Verify Local Images') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    docker image inspect invoiceguard-backend:latest

                    if ($LASTEXITCODE -ne 0) {
                        throw "Backend image not found"
                    }

                    docker image inspect invoiceguard-frontend:latest

                    if ($LASTEXITCODE -ne 0) {
                        throw "Frontend image not found"
                    }

                    Write-Host "Both images are available locally in Docker Desktop."
                '''
            }
        }
    }

    post {
        success {
            echo 'SUCCESS: InvoiceGuard Docker images created locally.'
        }

        failure {
            echo 'FAILURE: Check Jenkins Console Output.'
        }

        always {
            echo 'InvoiceGuard pipeline execution finished.'
        }
    }
}
```
