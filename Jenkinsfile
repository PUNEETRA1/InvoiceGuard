
pipeline {
    agent any

    environment {
        DOCKERHUB_USERNAME = 'prajwalachikkeri'

        BACKEND_IMAGE = 'prajwalachikkeri/invoiceguard-backend'
        FRONTEND_IMAGE = 'prajwalachikkeri/invoiceguard-frontend'

        IMAGE_TAG = "${BUILD_NUMBER}"

        DOCKERHUB_CREDS_ID = 'dockerhub-credentials'

        PYTHON_EXE = 'C:\\Users\\Admin\\AppData\\Local\\Python\\pythoncore-3.15-64\\python.exe'
    }

    stages {

        stage('Checkout') {
            steps {
                echo 'Downloading InvoiceGuard source code from GitHub'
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

                    .venv\\Scripts\\python.exe -m pip install -r backend\\requirements.txt
                '''
            }
        }

        stage('Automated Testing') {
            steps {
                echo 'Running backend Pytest tests'

                bat '''
                    .venv\\Scripts\\python.exe -m pytest -v --tb=short backend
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
                        throw "No HTML files found in frontend"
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
                            throw "JavaScript validation failed: $($file.FullName)"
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
                '''
            }
        }

        stage('Docker Hub Push') {
            steps {
                echo 'Logging in and pushing images to Docker Hub'

                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'DH_USER',
                        passwordVariable: 'DH_PASS'
                    )
                ]) {
                    powershell '''
                        if ($env:DH_USER -ne $env:DOCKERHUB_USERNAME) {
                            Write-Error "Docker Hub username does not match Jenkinsfile username"
                            exit 1
                        }

                        $env:DH_PASS | docker login -u $env:DH_USER --password-stdin

                        if ($LASTEXITCODE -ne 0) {
                            exit 1
                        }

                        try {
                            docker push "$env:BACKEND_IMAGE`:$env:IMAGE_TAG"
                            if ($LASTEXITCODE -ne 0) { exit 1 }

                            docker push "$env:BACKEND_IMAGE`:latest"
                            if ($LASTEXITCODE -ne 0) { exit 1 }

                            docker push "$env:FRONTEND_IMAGE`:$env:IMAGE_TAG"
                            if ($LASTEXITCODE -ne 0) { exit 1 }

                            docker push "$env:FRONTEND_IMAGE`:latest"
                            if ($LASTEXITCODE -ne 0) { exit 1 }

                            Write-Host "All Docker images pushed successfully"
                        }
                        finally {
                            docker logout
                        }
                    '''
                }
            }
        }

        stage('Deployment') {
            steps {
                echo 'Deploying InvoiceGuard using Docker Compose'

                bat '''
                    docker compose -p invoiceguard up -d --build

                    if errorlevel 1 exit /b 1
                '''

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
                            Write-Host "Waiting for application health... Attempt $i of 30"
                        }

                        Start-Sleep -Seconds 5
                    }

                    if (-not $healthy) {
                        throw "InvoiceGuard health checks failed"
                    }

                    Write-Host "Backend and frontend are healthy"
                '''
            }
        }
    }

    post {
        success {
            echo 'SUCCESS: InvoiceGuard pipeline completed!'
            echo 'Docker images built and pushed to Docker Hub.'
            echo 'Application deployment completed.'
        }

        failure {
            echo 'FAILED: InvoiceGuard pipeline failed.'
            echo 'Check Console Output to identify the error.'
        }

        always {
            echo 'InvoiceGuard pipeline execution finished.'
        }
    }
}
