
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 40, unit: 'MINUTES')
    }

    environment {
        DOCKERHUB_USERNAME = 'prajwalachikkeri'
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

                    Write-Host "Checking Python installation..."

                    if (!(Test-Path $env:PYTHON_EXE)) {
                        throw "Python executable not found: $env:PYTHON_EXE"
                    }

                    & $env:PYTHON_EXE --version
                    if ($LASTEXITCODE -ne 0) {
                        throw "Python execution failed."
                    }

                    if (!(Test-Path ".venv\\Scripts\\python.exe")) {
                        & $env:PYTHON_EXE -m venv .venv

                        if ($LASTEXITCODE -ne 0) {
                            throw "Virtual environment creation failed."
                        }
                    }

                    $VENV_PYTHON = ".venv\\Scripts\\python.exe"

                    & $VENV_PYTHON -m pip install --upgrade pip

                    if ($LASTEXITCODE -ne 0) {
                        throw "Pip upgrade failed."
                    }

                    & $VENV_PYTHON -m pip install -r backend\\requirements.txt

                    if ($LASTEXITCODE -ne 0) {
                        throw "Python dependency installation failed."
                    }

                    Write-Host "Python setup completed successfully."
                '''
            }
        }

        stage('Backend Tests') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    Write-Host "Running backend tests..."

                    & ".venv\\Scripts\\python.exe" -m pytest -v --tb=short backend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Backend tests failed."
                    }

                    Write-Host "Backend tests passed."
                '''
            }
        }

        stage('Docker Build') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    Write-Host "Checking Docker..."

                    docker version

                    if ($LASTEXITCODE -ne 0) {
                        throw "Docker is unavailable."
                    }

                    Write-Host "Building backend image..."

                    docker build `
                        -t "${env:DOCKERHUB_USERNAME}/invoiceguard-backend:${env:IMAGE_TAG}" `
                        -t "${env:DOCKERHUB_USERNAME}/invoiceguard-backend:latest" `
                        ./backend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Backend Docker build failed."
                    }

                    Write-Host "Building frontend image..."

                    docker build `
                        -t "${env:DOCKERHUB_USERNAME}/invoiceguard-frontend:${env:IMAGE_TAG}" `
                        -t "${env:DOCKERHUB_USERNAME}/invoiceguard-frontend:latest" `
                        ./frontend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Frontend Docker build failed."
                    }

                    Write-Host "Docker images built successfully."
                '''
            }
        }

        stage('Docker Hub Login and Push') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-push',
                        usernameVariable: 'DOCKER_USER',
                        passwordVariable: 'DOCKER_PASSWORD'
                    )
                ]) {
                    powershell '''
                        $ErrorActionPreference = "Stop"

                        Write-Host "Logging in to Docker Hub..."

                        $env:DOCKER_PASSWORD |
                            docker login --username $env:DOCKER_USER --password-stdin

                        if ($LASTEXITCODE -ne 0) {
                            throw "Docker Hub login failed."
                        }

                        Write-Host "Pushing backend image..."

                        docker push "${env:DOCKERHUB_USERNAME}/invoiceguard-backend:${env:IMAGE_TAG}"
                        if ($LASTEXITCODE -ne 0) {
                            throw "Backend version image push failed."
                        }

                        docker push "${env:DOCKERHUB_USERNAME}/invoiceguard-backend:latest"
                        if ($LASTEXITCODE -ne 0) {
                            throw "Backend latest image push failed."
                        }

                        Write-Host "Pushing frontend image..."

                        docker push "${env:DOCKERHUB_USERNAME}/invoiceguard-frontend:${env:IMAGE_TAG}"
                        if ($LASTEXITCODE -ne 0) {
                            throw "Frontend version image push failed."
                        }

                        docker push "${env:DOCKERHUB_USERNAME}/invoiceguard-frontend:latest"
                        if ($LASTEXITCODE -ne 0) {
                            throw "Frontend latest image push failed."
                        }

                        Write-Host "Docker Hub push completed."

                        docker logout
                    '''
                }
            }
        }

        stage('Deploy with Docker Compose') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    if (!(Test-Path "docker-compose.yml") -and
                        !(Test-Path "compose.yml")) {
                        throw "Docker Compose file not found in project root."
                    }

                    Write-Host "Validating Docker Compose..."

                    docker compose -p invoiceguard config

                    if ($LASTEXITCODE -ne 0) {
                        throw "Docker Compose configuration failed."
                    }

                    Write-Host "Deploying InvoiceGuard..."

                    docker compose -p invoiceguard up -d --force-recreate --remove-orphans --wait --wait-timeout 180

                    if ($LASTEXITCODE -ne 0) {
                        docker compose -p invoiceguard logs --tail 100
                        throw "Docker Compose deployment failed."
                    }

                    docker compose -p invoiceguard ps

                    Write-Host "Deployment completed."
                '''
            }
        }

        stage('Application Health Check') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    Write-Host "Checking backend health..."

                    $backendStatus = docker inspect --format='{{.State.Health.Status}}' invoiceguard-backend

                    if ($LASTEXITCODE -ne 0 -or $backendStatus -ne "healthy") {
                        docker logs --tail 100 invoiceguard-backend
                        throw "Backend health check failed."
                    }

                    Write-Host "Backend is healthy."

                    Write-Host "Checking frontend container..."

                    $frontendStatus = docker inspect --format='{{.State.Status}}' invoiceguard-frontend

                    if ($LASTEXITCODE -ne 0 -or $frontendStatus -ne "running") {
                        docker logs --tail 100 invoiceguard-frontend
                        throw "Frontend container is not running."
                    }

                    Write-Host "Checking frontend HTTP response..."

                    $response = Invoke-WebRequest `
                        -Uri "http://localhost:8080" `
                        -UseBasicParsing `
                        -TimeoutSec 30

                    if ($response.StatusCode -ne 200) {
                        throw "Frontend HTTP health check failed."
                    }

                    Write-Host "Frontend is responding successfully."
                    Write-Host "InvoiceGuard application is running."
                    Write-Host "URL: http://localhost:8080"
                '''
            }
        }
    }

    post {
        success {
            echo 'SUCCESS: InvoiceGuard CI/CD pipeline completed.'
            echo 'Application URL: http://localhost:8080'
        }

        failure {
            echo 'FAILURE: InvoiceGuard pipeline failed. Check the failed stage in Console Output.'
        }

        always {
            echo 'InvoiceGuard pipeline execution finished.'
        }
    }
}
