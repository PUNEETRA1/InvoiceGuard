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
                        if ($LASTEXITCODE -ne 0) {
                            throw "Virtual environment creation failed"
                        }
                    }

                    & .venv\\Scripts\\python.exe -m pip install --upgrade pip
                    if ($LASTEXITCODE -ne 0) {
                        throw "Pip upgrade failed"
                    }

                    & .venv\\Scripts\\python.exe -m pip install -r backend\\requirements.txt
                    if ($LASTEXITCODE -ne 0) {
                        throw "Dependency installation failed"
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

                    Write-Host "Checking Docker Desktop..."

                    docker version

                    if ($LASTEXITCODE -ne 0) {
                        throw "Docker Desktop is not running or unavailable"
                    }

                    Write-Host "Building backend Docker image..."

                    docker build -t invoiceguard-backend:$env:IMAGE_TAG -t invoiceguard-backend:latest ./backend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Backend image build failed"
                    }

                    Write-Host "Building frontend Docker image..."

                    docker build -t invoiceguard-frontend:$env:IMAGE_TAG -t invoiceguard-frontend:latest ./frontend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Frontend image build failed"
                    }

                    Write-Host "Both Docker images built successfully."
                '''
            }
        }

        stage('Verify Docker Images') {
            steps {
                powershell '''
                    Write-Host "Checking backend image..."

                    docker image inspect invoiceguard-backend:latest

                    if ($LASTEXITCODE -ne 0) {
                        throw "Backend image not found"
                    }

                    Write-Host "Checking frontend image..."

                    docker image inspect invoiceguard-frontend:latest

                    if ($LASTEXITCODE -ne 0) {
                        throw "Frontend image not found"
                    }

                    Write-Host "Displaying locally created images..."

                    docker images invoiceguard-backend
                    docker images invoiceguard-frontend

                    Write-Host "Both images are available in Docker Desktop."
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
