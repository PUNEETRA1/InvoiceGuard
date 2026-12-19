
pipeline {
    agent any

    environment {
        DOCKERHUB_USERNAME = "${env.DOCKERHUB_USERNAME ?: 'your-dockerhub-username'}"
        BACKEND_IMAGE      = "${DOCKERHUB_USERNAME}/invoiceguard-backend"
        FRONTEND_IMAGE     = "${DOCKERHUB_USERNAME}/invoiceguard-frontend"
        IMAGE_TAG          = "${env.BUILD_NUMBER ?: 'latest'}"
        DOCKERHUB_CREDS_ID = "dockerhub-credentials"
        PYTHON_EXE         = "C:\\Users\\Admin\\AppData\\Local\\Python\\pythoncore-3.15-64\\python.exe"
    }

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    stages {

        stage('Checkout') {
            steps {
                echo '=== Stage 1: Checking out InvoiceGuard source code ==='
                checkout scm
            }
        }

        stage('Backend Dependency Installation') {
            steps {
                echo '=== Stage 2: Installing Python backend dependencies ==='
                dir('backend') {
                    script {
                        if (isUnix()) {
                            sh '''
                                python3 -m venv .venv
                                .venv/bin/python -m pip install --upgrade pip
                                .venv/bin/python -m pip install -r requirements.txt
                            '''
                        } else {
                            bat '''
                                "%PYTHON_EXE%" -m venv .venv
                                ".venv\\Scripts\\python.exe" -m pip install --upgrade pip
                                ".venv\\Scripts\\python.exe" -m pip install -r requirements.txt
                            '''
                        }
                    }
                }
            }
        }

        stage('Automated Testing') {
            steps {
                echo '=== Stage 3: Running Pytest automated test suite ==='
                dir('backend') {
                    script {
                        if (isUnix()) {
                            sh '''
                                .venv/bin/python -m pytest -v --tb=short
                            '''
                        } else {
                            bat '''
                                ".venv\\Scripts\\python.exe" -m pytest -v --tb=short
                            '''
                        }
                    }
                }
            }
        }

        stage('Frontend Validation') {
            steps {
                echo '=== Stage 4: Validating frontend files and JavaScript syntax ==='
                dir('frontend') {
                    script {
                        if (isUnix()) {
                            sh '''
                                for f in index.html login.html dashboard.html suppliers.html add-supplier.html invoices.html add-invoice.html invoice-details.html approvals.html reports.html users.html audit-logs.html; do
                                    test -f "$f" || { echo "Missing required HTML file: $f"; exit 1; }
                                done

                                if command -v node >/dev/null 2>&1; then
                                    for j in js/*.js; do
                                        node --check "$j" || exit 1
                                    done
                                    echo "All JS files passed syntax check."
                                else
                                    echo "Node.js not installed; skipped JS syntax check."
                                fi
                            '''
                        } else {
                            powershell '''
                                $pages = @('index.html','login.html','dashboard.html','suppliers.html','add-supplier.html','invoices.html','add-invoice.html','invoice-details.html','approvals.html','reports.html','users.html','audit-logs.html')

                                foreach ($p in $pages) {
                                    if (-not (Test-Path $p)) {
                                        Write-Error "Missing required HTML file: $p"
                                        exit 1
                                    }
                                }

                                if (Get-Command node -ErrorAction SilentlyContinue) {
                                    Get-ChildItem js/*.js | ForEach-Object {
                                        node --check $_.FullName
                                        if ($LASTEXITCODE -ne 0) {
                                            exit 1
                                        }
                                    }
                                    Write-Host "All JS files passed syntax check."
                                } else {
                                    Write-Host "Node.js not found; skipped JS syntax check."
                                }
                            '''
                        }
                    }
                }
            }
        }

        stage('Docker Build') {
            steps {
                echo '=== Stage 5: Building frontend and backend Docker images ==='
                script {
                    if (isUnix()) {
                        sh """
                            docker build -t ${BACKEND_IMAGE}:${IMAGE_TAG} -t ${BACKEND_IMAGE}:latest ./backend
                            docker build -t ${FRONTEND_IMAGE}:${IMAGE_TAG} -t ${FRONTEND_IMAGE}:latest ./frontend
                        """
                    } else {
                        bat """
                            docker build -t ${BACKEND_IMAGE}:${IMAGE_TAG} -t ${BACKEND_IMAGE}:latest ./backend
                            docker build -t ${FRONTEND_IMAGE}:${IMAGE_TAG} -t ${FRONTEND_IMAGE}:latest ./frontend
                        """
                    }
                }
            }
        }

        stage('Docker Hub Push') {
            when {
                expression {
                    return env.DOCKERHUB_USERNAME &&
                           env.DOCKERHUB_USERNAME != 'your-dockerhub-username'
                }
            }
            steps {
                echo '=== Stage 6: Authenticating and pushing images to Docker Hub ==='

                withCredentials([usernamePassword(
                    credentialsId: "${DOCKERHUB_CREDS_ID}",
                    usernameVariable: 'DH_USER',
                    passwordVariable: 'DH_PASS'
                )]) {
                    script {
                        if (isUnix()) {
                            sh """
                                echo "\$DH_PASS" | docker login -u "\$DH_USER" --password-stdin
                                docker push ${BACKEND_IMAGE}:${IMAGE_TAG}
                                docker push ${BACKEND_IMAGE}:latest
                                docker push ${FRONTEND_IMAGE}:${IMAGE_TAG}
                                docker push ${FRONTEND_IMAGE}:latest
                                docker logout
                            """
                        } else {
                            bat """
                                echo %DH_PASS%| docker login -u %DH_USER% --password-stdin
                                docker push ${BACKEND_IMAGE}:${IMAGE_TAG}
                                docker push ${BACKEND_IMAGE}:latest
                                docker push ${FRONTEND_IMAGE}:${IMAGE_TAG}
                                docker push ${FRONTEND_IMAGE}:latest
                                docker logout
                            """
                        }
                    }
                }
            }
        }

        stage('Deployment') {
            steps {
                echo '=== Stage 7: Deploying with Docker Compose and checking health ==='

                script {
                    if (isUnix()) {
                        sh """
                            export DOCKERHUB_USERNAME=${DOCKERHUB_USERNAME}
                            export IMAGE_TAG=${IMAGE_TAG}

                            docker compose -p invoiceguard up -d --build

                            sleep 10

                            curl -sf http://127.0.0.1:8080/api/v1/health
                            curl -sfI http://127.0.0.1:8080/ | head -n 1
                        """
                    } else {
                        bat """
                            set DOCKERHUB_USERNAME=${DOCKERHUB_USERNAME}
                            set IMAGE_TAG=${IMAGE_TAG}

                            docker compose -p invoiceguard up -d --build
                        """

                        powershell '''
                            Start-Sleep -Seconds 10

                            $health = Invoke-RestMethod -Uri "http://127.0.0.1:8080/api/v1/health" -TimeoutSec 10

                            if ($health.status -ne "ok") {
                                Write-Error "Backend health check failed"
                                exit 1
                            }

                            $fe = Invoke-WebRequest -Uri "http://127.0.0.1:8080/" -UseBasicParsing -TimeoutSec 10

                            if ($fe.StatusCode -ne 200) {
                                Write-Error "Frontend health check failed"
                                exit 1
                            }

                            Write-Host "Deployment health checks passed!"
                        '''
                    }
                }
            }
        }
    }

    post {
        success {
            echo "InvoiceGuard pipeline succeeded (Build #${env.BUILD_NUMBER})."
        }

        failure {
            echo "InvoiceGuard pipeline FAILED (Build #${env.BUILD_NUMBER}). Review stage logs above."
        }
    }
}
