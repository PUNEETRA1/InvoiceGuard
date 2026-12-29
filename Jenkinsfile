```groovy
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

                    if (!(Test-Path $env:PYTHON_EXE)) {
                        throw "Python executable not found."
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
                        throw "Dependency installation failed."
                    }

                    Write-Host "Python setup completed."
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

                        Write-Host "Docker Hub login successful."

                        $images = @(
                            "${env:DOCKERHUB_USERNAME}/invoiceguard-backend:${env:IMAGE_TAG}",
                            "${env:DOCKERHUB_USERNAME}/invoiceguard-backend:latest",
                            "${env:DOCKERHUB_USERNAME}/invoiceguard-frontend:${env:IMAGE_TAG}",
                            "${env:DOCKERHUB_USERNAME}/invoiceguard-frontend:latest"
                        )

                        foreach ($image in $images) {
                            Write-Host "Pushing image: $image"

                            docker push $image

                            if ($LASTEXITCODE -ne 0) {
                                throw "Docker push failed for $image"
                            }
                        }

                        Write-Host "All Docker images pushed successfully."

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
                        throw "Docker Compose file not found."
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

                    $frontendStatus = docker inspect --format='{{.State.Status}}' invoiceguard-frontend

                    if ($LASTEXITCODE -ne 0 -or $frontendStatus -ne "running") {
                        docker logs --tail 100 invoiceguard-frontend
                        throw "Frontend container is not running."
                    }

                    Write-Host "Frontend container is running."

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

            slackSend(
                channel: '#invoiceguard-alerts',
                color: 'good',
                tokenCredentialId: 'slack-token',
                message: """
:white_check_mark: *INVOICEGUARD PIPELINE SUCCESS*

*Project:* ${env.JOB_NAME}
*Build Number:* #${env.BUILD_NUMBER}
*Status:* SUCCESS
*Docker Images:* Built and pushed successfully
*Deployment:* Successful
*Application URL:* http://localhost:8080

<${env.BUILD_URL}|View Jenkins Build>
"""
            )
        }

        failure {
            echo 'FAILURE: InvoiceGuard pipeline failed.'

            slackSend(
                channel: '#invoiceguard-alerts',
                color: 'danger',
                tokenCredentialId: 'slack-token',
                message: """
:x: *INVOICEGUARD PIPELINE FAILED*

*Project:* ${env.JOB_NAME}
*Build Number:* #${env.BUILD_NUMBER}
*Status:* FAILURE

Please check Jenkins Console Output for details.

<${env.BUILD_URL}|View Failed Build>
"""
            )
        }

        aborted {
            echo 'InvoiceGuard pipeline was aborted.'

            slackSend(
                channel: '#invoiceguard-alerts',
                color: 'warning',
                tokenCredentialId: 'slack-token',
                message: """
:warning: *INVOICEGUARD PIPELINE ABORTED*

*Project:* ${env.JOB_NAME}
*Build Number:* #${env.BUILD_NUMBER}
*Status:* ABORTED

<${env.BUILD_URL}|View Jenkins Build>
"""
            )
        }

        always {
            echo 'InvoiceGuard pipeline execution finished.'
        }
    }
}
```