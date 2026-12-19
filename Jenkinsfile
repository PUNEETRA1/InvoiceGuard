
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    environment {
        DOCKERHUB_USERNAME = 'prajwalachikkeri'
        IMAGE_TAG = "${BUILD_NUMBER}"
        BACKEND_IMAGE = 'prajwalachikkeri/invoiceguard-backend'
        FRONTEND_IMAGE = 'prajwalachikkeri/invoiceguard-frontend'
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
                echo 'Source code downloaded successfully.'
            }
        }

        stage('Python Setup') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    $python = "C:\\Users\\Admin\\AppData\\Local\\Python\\pythoncore-3.15-64\\python.exe"

                    if (!(Test-Path $python)) {
                        throw "Python executable not found: $python"
                    }

                    if (!(Test-Path ".venv\\Scripts\\python.exe")) {
                        & $python -m venv .venv
                        if ($LASTEXITCODE -ne 0) {
                            throw "Virtual environment creation failed"
                        }
                    }

                    & ".venv\\Scripts\\python.exe" -m pip install --upgrade pip
                    if ($LASTEXITCODE -ne 0) {
                        throw "Pip upgrade failed"
                    }

                    & ".venv\\Scripts\\python.exe" -m pip install -r backend\\requirements.txt
                    if ($LASTEXITCODE -ne 0) {
                        throw "Backend dependency installation failed"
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
                        throw "Backend tests failed"
                    }
                '''
            }
        }

        stage('Docker Build') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    docker build -t "${env:BACKEND_IMAGE}:${env:IMAGE_TAG}" -t "${env:BACKEND_IMAGE}:latest" -f backend/Dockerfile backend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Backend Docker build failed"
                    }

                    docker build -t "${env:FRONTEND_IMAGE}:${env:IMAGE_TAG}" -t "${env:FRONTEND_IMAGE}:latest" -f frontend/Dockerfile frontend

                    if ($LASTEXITCODE -ne 0) {
                        throw "Frontend Docker build failed"
                    }
                '''
            }
        }

        stage('Docker Hub Login and Push') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-push',
                        usernameVariable: 'DH_USER',
                        passwordVariable: 'DH_PASS'
                    )
                ]) {
                    powershell '''
                        $ErrorActionPreference = "Stop"

                        $env:DOCKER_CONFIG = Join-Path $env:WORKSPACE ".docker-config"
                        New-Item -ItemType Directory -Force -Path $env:DOCKER_CONFIG | Out-Null

                        $scriptPath = Join-Path $env:WORKSPACE "docker_login_test.py"

                        $pythonScript = @'
import os
import subprocess
import sys

result = subprocess.run(
    [
        "docker",
        "login",
        "--username",
        os.environ["DH_USER"],
        "--password-stdin"
    ],
    input=(os.environ["DH_PASS"] + "\\n").encode("utf-8")
)

sys.exit(result.returncode)
'@

                        [System.IO.File]::WriteAllText(
                            $scriptPath,
                            $pythonScript,
                            [System.Text.Encoding]::ASCII
                        )

                        try {
                            & ".venv\\Scripts\\python.exe" $scriptPath

                            if ($LASTEXITCODE -ne 0) {
                                throw "Docker Hub login failed"
                            }

                            Write-Host "Docker Hub login successful"

                            docker push "${env:BACKEND_IMAGE}:${env:IMAGE_TAG}"
                            if ($LASTEXITCODE -ne 0) {
                                throw "Backend image push failed"
                            }

                            docker push "${env:BACKEND_IMAGE}:latest"
                            if ($LASTEXITCODE -ne 0) {
                                throw "Backend latest image push failed"
                            }

                            docker push "${env:FRONTEND_IMAGE}:${env:IMAGE_TAG}"
                            if ($LASTEXITCODE -ne 0) {
                                throw "Frontend image push failed"
                            }

                            docker push "${env:FRONTEND_IMAGE}:latest"
                            if ($LASTEXITCODE -ne 0) {
                                throw "Frontend latest image push failed"
                            }

                            Write-Host "Both Docker images pushed successfully"
                        }
                        finally {
                            docker logout 2>$null
                            Remove-Item $env:DOCKER_CONFIG -Recurse -Force -ErrorAction SilentlyContinue
                            Remove-Item $scriptPath -Force -ErrorAction SilentlyContinue
                        }
                    '''
                }
            }
        }

        stage('Deploy with Docker Compose') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    docker compose -p invoiceguard config
                    if ($LASTEXITCODE -ne 0) {
                        throw "Docker Compose configuration is invalid"
                    }

                    docker compose -p invoiceguard up -d --force-recreate --remove-orphans

                    if ($LASTEXITCODE -ne 0) {
                        throw "Docker Compose deployment failed"
                    }

                    docker compose -p invoiceguard ps
                '''
            }
        }

        stage('Application Health Check') {
            steps {
                powershell '''
                    $ErrorActionPreference = "Stop"

                    $url = "http://127.0.0.1:8080/api/v1/health"
                    $success = $false

                    for ($i = 1; $i -le 30; $i++) {
                        try {
                            $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 5

                            if ($response.StatusCode -eq 200) {
                                Write-Host "InvoiceGuard health check successful"
                                $success = $true
                                break
                            }
                        }
                        catch {
                            Write-Host "Waiting for application... Attempt $i of 30"
                            Start-Sleep -Seconds 5
                        }
                    }

                    if (!$success) {
                        docker compose -p invoiceguard logs --tail 100
                        throw "Application health check failed"
                    }
                '''
            }
        }
    }

    post {
        success {
            echo 'InvoiceGuard pipeline completed successfully.'
            echo 'Frontend: http://127.0.0.1:8080/'
            echo 'Backend health: http://127.0.0.1:8080/api/v1/health'
        }

        failure {
            echo 'InvoiceGuard pipeline failed. Check the failed stage in Jenkins.'
        }

        always {
            echo 'Pipeline execution finished.'
        }
    }
}
