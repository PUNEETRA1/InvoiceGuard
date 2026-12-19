
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    environment {
        DOCKERHUB_USERNAME = 'prajwalachikkeri'

        BACKEND_IMAGE = 'prajwalachikkeri/invoiceguard-backend'
        FRONTEND_IMAGE = 'prajwalachikkeri/invoiceguard-frontend'

        IMAGE_TAG = "${BUILD_NUMBER}"

        DOCKERHUB_CREDS_ID = 'dockerhub-push'

        PYTHON_EXE = 'C:\\Users\\Admin\\AppData\\Local\\Python\\pythoncore-3.15-64\\python.exe'
    }

    stages {

        stage('Checkout') {
            steps {
                echo 'Downloading InvoiceGuard source code'
                checkout scm
            }
        }

        stage('Backend Dependency Installation') {
            steps {
                echo 'Installing backend dependencies'

                bat '''
                    if not exist .venv (
                        "%PYTHON_EXE%" -m venv .venv
                    )

                    .venv\\Scripts\\python.exe -m pip install --upgrade pip

                    if errorlevel 1 exit /b 1

                    .venv\\Scripts\\python.exe -m pip install -r backend\\requirements.txt

                    if errorlevel 1 exit /b 1
                '''
            }
        }

        stage('Automated Testing') {
            steps {
                echo 'Running backend automated tests'

                bat '''
                    .venv\\Scripts\\python.exe -m pytest -v --tb=short backend

                    if errorlevel 1 exit /b 1
                '''
            }
        }

        stage('Frontend Validation') {
            steps {
                echo 'Validating frontend files'

                powershell '''
                    $ErrorActionPreference = "Stop"

                    $htmlFiles = Get-ChildItem -Path "frontend" -Filter "*.html" -Recurse

                    if ($htmlFiles.Count -eq 0) {
                        throw "No HTML files found"
                    }

                    foreach ($file in $htmlFiles) {
                        if ($file.Length -eq 0) {
                            throw "Empty HTML file: $($file.FullName)"
                        }
                    }

                    Write-Host "HTML validation successful"

                    $jsFiles = Get-ChildItem -Path "frontend" -Filter "*.js" -Recurse

                    foreach ($file in $jsFiles) {
                        node --check $file.FullName

                        if ($LASTEXITCODE -ne 0) {
                            throw "JavaScript validation failed"
                        }
                    }

                    Write-Host "JavaScript validation successful"
                '''
            }
        }

        stage('Docker Build') {
            steps {
                echo 'Building InvoiceGuard Docker images'

                bat '''
                    docker build -t "%BACKEND_IMAGE%:%IMAGE_TAG%" -t "%BACKEND_IMAGE%:latest" ./backend

                    if errorlevel 1 exit /b 1

                    docker build -t "%FRONTEND_IMAGE%:%IMAGE_TAG%" -t "%FRONTEND_IMAGE%:latest" ./frontend

                    if errorlevel 1 exit /b 1

                    echo Docker images built successfully
                '''
            }
        }

        stage('Docker Hub Credential Test') {
            steps {
                echo 'Testing Jenkins Docker Hub credentials'

                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-push',
                        usernameVariable: 'DH_USER',
                        passwordVariable: 'DH_PASS'
                    )
                ]) {
                    powershell '''
                        $ErrorActionPreference = "Stop"

                        Write-Host "Checking Docker Hub credentials"
                        Write-Host "Username: $env:DH_USER"
                        Write-Host "Password received: $([bool]$env:DH_PASS)"
                        Write-Host "Password length: $($env:DH_PASS.Length)"

                        if ($env:DH_USER -ne $env:DOCKERHUB_USERNAME) {
                            throw "Docker Hub username mismatch"
                        }

                        if ([string]::IsNullOrWhiteSpace($env:DH_PASS)) {
                            throw "Docker Hub password is empty"
                        }

                        $env:DOCKER_CONFIG = Join-Path $env:WORKSPACE ".docker-test-config"

                        New-Item -ItemType Directory -Force -Path $env:DOCKER_CONFIG | Out-Null

                        try {
                            $pythonCode = 'import os, subprocess, sys; result = subprocess.run(["docker", "login", "--username", os.environ["DH_USER"], "--password-stdin"], input=os.environ["DH_PASS"] + "\\n", text=True); sys.exit(result.returncode)'

                            & ".venv\\Scripts\\python.exe" -c $pythonCode

                            if ($LASTEXITCODE -ne 0) {
                                throw "Docker Hub authentication failed. Check Jenkins credential binding."
                            }

                            Write-Host "SUCCESS: Jenkins authenticated with Docker Hub"
                        }
                        finally {
                            docker logout
                            Remove-Item $env:DOCKER_CONFIG -Recurse -Force -ErrorAction SilentlyContinue
                        }
                    '''
                }
            }
        }

        stage('Docker Hub Push') {
            steps {
                echo 'Pushing InvoiceGuard images to Docker Hub'

                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-push',
                        usernameVariable: 'DH_USER',
                        passwordVariable: 'DH_PASS'
                    )
                ]) {
                    powershell '''
                        $ErrorActionPreference = "Stop"

                        $env:DOCKER_CONFIG = Join-Path $env:WORKSPACE ".docker-push-config"

                        New-Item -ItemType Directory -Force -Path $env:DOCKER_CONFIG | Out-Null

                        try {
                            $pythonCode = 'import os, subprocess, sys; result = subprocess.run(["docker", "login", "--username", os.environ["DH_USER"], "--password-stdin"], input=os.environ["DH_PASS"] + "\\n", text=True); sys.exit(result.returncode)'

                            & ".venv\\Scripts\\python.exe" -c $pythonCode

                            if ($LASTEXITCODE -ne 0) {
                                throw "Docker Hub login failed"
                            }

                            Write-Host "Docker Hub login successful"

                            docker push "$env:BACKEND_IMAGE`:$env:IMAGE_TAG"
                            if ($LASTEXITCODE -ne 0) {
                                throw "Backend image push failed"
                            }

                            docker push "$env:BACKEND_IMAGE`:latest"
                            if ($LASTEXITCODE -ne 0) {
                                throw "Backend latest image push failed"
                            }

                            docker push "$env:FRONTEND_IMAGE`:$env:IMAGE_TAG"
                            if ($LASTEXITCODE -ne 0) {
                                throw "Frontend image push failed"
                            }

                            docker push "$env:FRONTEND_IMAGE`:latest"
                            if ($LASTEXITCODE -ne 0) {
                                throw "Frontend latest image push failed"
                            }

                            Write-Host "SUCCESS: All images pushed to Docker Hub"
                        }
                        finally {
                            docker logout
                            Remove-Item $env:DOCKER_CONFIG -Recurse -Force -ErrorAction SilentlyContinue
                        }
                    '''
                }
            }
        }

        stage('Deployment') {
            steps {
                echo 'Deploying InvoiceGuard using Docker Compose'

                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-push',
                        usernameVariable: 'DH_USER',
                        passwordVariable: 'DH_PASS'
                    )
                ]) {
                    powershell '''
                        $ErrorActionPreference = "Stop"

                        $env:DOCKER_CONFIG = Join-Path $env:WORKSPACE ".docker-deploy-config"

                        New-Item -ItemType Directory -Force -Path $env:DOCKER_CONFIG | Out-Null

                        try {
                            $pythonCode = 'import os, subprocess, sys; result = subprocess.run(["docker", "login", "--username", os.environ["DH_USER"], "--password-stdin"], input=os.environ["DH_PASS"] + "\\n", text=True); sys.exit(result.returncode)'

                            & ".venv\\Scripts\\python.exe" -c $pythonCode

                            if ($LASTEXITCODE -ne 0) {
                                throw "Docker Hub login failed during deployment"
                            }

                            Write-Host "Pulling latest InvoiceGuard images"

                            docker compose -p invoiceguard pull

                            if ($LASTEXITCODE -ne 0) {
                                throw "Docker Compose pull failed"
                            }

                            Write-Host "Starting InvoiceGuard containers"

                            docker compose -p invoiceguard up -d

                            if ($LASTEXITCODE -ne 0) {
                                throw "Docker Compose deployment failed"
                            }

                            Write-Host "Deployment command completed successfully"
                        }
                        finally {
                            docker logout
                            Remove-Item $env:DOCKER_CONFIG -Recurse -Force -ErrorAction SilentlyContinue
                        }
                    '''
                }
            }
        }

        stage('Health Check') {
            steps {
                echo 'Checking InvoiceGuard application health'

                powershell '''
                    $ErrorActionPreference = "Stop"

                    $healthy = $false

                    for ($i = 1; $i -le 30; $i++) {
                        try {
                            $backend = Invoke-RestMethod `
                                -Uri "http://127.0.0.1:8080/api/v1/health" `
                                -TimeoutSec 5

                            $frontend = Invoke-WebRequest `
                                -Uri "http://127.0.0.1:8080/" `
                                -UseBasicParsing `
                                -TimeoutSec 5

                            if ($backend.status -eq "ok" -and $frontend.StatusCode -eq 200) {
                                $healthy = $true
                                break
                            }
                        }
                        catch {
                            Write-Host "Waiting for application. Attempt $i of 30"
                        }

                        Start-Sleep -Seconds 5
                    }

                    if (-not $healthy) {
                        throw "InvoiceGuard health checks failed"
                    }

                    Write-Host "SUCCESS: Backend and frontend are healthy"
                '''
            }
        }
    }

    post {
        success {
            echo 'SUCCESS: InvoiceGuard pipeline completed!'
            echo 'Docker images pushed to Docker Hub.'
            echo 'Application deployed successfully.'
        }

        failure {
            echo 'FAILED: InvoiceGuard pipeline failed.'
            echo 'Check the failed stage in Console Output.'
        }

        always {
            echo 'InvoiceGuard pipeline execution finished.'
        }
    }
}
