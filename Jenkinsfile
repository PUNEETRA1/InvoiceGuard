
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 30, unit: 'MINUTES')
    }

    environment {
        DOCKERHUB_USERNAME = 'prajwalachikkeri'
        DOCKER_CREDENTIALS_ID = 'dockerhub-push'
        IMAGE_TAG = "${BUILD_NUMBER}"
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
                echo 'Source code checkout completed.'
            }
        }

        stage('Python Setup') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    python --version

                    if (!(Test-Path ".venv\\Scripts\\python.exe")) {
                        python -m venv .venv
                    }

                    & ".venv\\Scripts\\python.exe" -m pip install --upgrade pip
                    & ".venv\\Scripts\\python.exe" -m pip install -r backend\\requirements.txt

                    if ($LASTEXITCODE -ne 0) {
                        throw "Python dependency installation failed."
                    }
                '''
            }
        }

        stage('Backend Tests') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    & ".venv\\Scripts\\python.exe" -m pytest -v --tb=short backend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Backend tests failed."
                    }
                '''
            }
        }

        stage('Docker Build') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    docker version
                    if ($LASTEXITCODE -ne 0) {
                        throw "Docker is not available."
                    }

                    docker build `
                        -t prajwalachikkeri/invoiceguard-backend:${env:IMAGE_TAG} `
                        -t prajwalachikkeri/invoiceguard-backend:latest `
                        ./backend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Backend Docker build failed."
                    }

                    docker build `
                        -t prajwalachikkeri/invoiceguard-frontend:${env:IMAGE_TAG} `
                        -t prajwalachikkeri/invoiceguard-frontend:latest `
                        ./frontend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Frontend Docker build failed."
                    }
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

                        $env:DOCKER_PASSWORD |
                            docker login --username $env:DOCKER_USER --password-stdin

                        if ($LASTEXITCODE -ne 0) {
                            throw "Docker Hub login failed."
                        }

                        docker push prajwalachikkeri/invoiceguard-backend:${env:IMAGE_TAG}
                        if ($LASTEXITCODE -ne 0) {
                            throw "Backend image push failed."
                        }

                        docker push prajwalachikkeri/invoiceguard-backend:latest
                        if ($LASTEXITCODE -ne 0) {
                            throw "Backend latest image push failed."
                        }

                        docker push prajwalachikkeri/invoiceguard-frontend:${env:IMAGE_TAG}
                        if ($LASTEXITCODE -ne 0) {
                            throw "Frontend image push failed."
                        }

                        docker push prajwalachikkeri/invoiceguard-frontend:latest
                        if ($LASTEXITCODE -ne 0) {
                            throw "Frontend latest image push failed."
                        }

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

                    docker compose -p invoiceguard config
                    if ($LASTEXITCODE -ne 0) {
                        throw "Docker Compose configuration is invalid."
                    }

                    docker compose -p invoiceguard up -d --force-recreate --remove-orphans --wait --wait-timeout 180

                    if ($LASTEXITCODE -ne 0) {
                        docker compose -p invoiceguard logs --tail 100
                        throw "Docker Compose deployment failed."
                    }

                    docker compose -p invoiceguard ps
                '''
            }
        }

        stage('Application Health Check') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    $backendStatus = docker inspect --format='{{.State.Health.Status}}' invoiceguard-backend 2>$null

                    if ($LASTEXITCODE -ne 0 -or $backendStatus -ne "healthy") {
                        docker logs --tail 100 invoiceguard-backend
                        throw "Backend container is not healthy."
                    }

                    $frontendStatus = docker inspect --format='{{.State.Status}}' invoiceguard-frontend 2>$null

                    if ($LASTEXITCODE -ne 0 -or $frontendStatus -ne "running") {
                        docker logs --tail 100 invoiceguard-frontend
                        throw "Frontend container is not running."
                    }

                    $response = Invoke-WebRequest `
                        -Uri "http://localhost:8080" `
                        -UseBasicParsing `
                        -TimeoutSec 20

                    if ($response.StatusCode -ne 200) {
                        throw "Frontend health check failed."
                    }

                    Write-Host "Backend is healthy."
                    Write-Host "Frontend is running."
                    Write-Host "InvoiceGuard application is available at http://localhost:8080"
                '''
            }
        }
    }

    post {
        success {
            echo 'SUCCESS: InvoiceGuard pipeline completed successfully.'
            echo 'Application URL: http://localhost:8080'
        }

        failure {
            echo 'FAILED: InvoiceGuard pipeline failed. Check the failed stage console output.'
        }

        always {
            echo 'InvoiceGuard pipeline execution finished.'
        }
    }
}
