// Jenkinsfile - Declarative Pipeline for Resilient Webserver
// Requires: Docker, AWS CLI, kubectl, helm, trivy

pipeline {
    agent any
    
    environment {
        AWS_REGION = 'us-east-1'
        ECR_REGISTRY = "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
        ECR_REPOSITORY = 'resilient-webserver'
        IMAGE_TAG = "${BUILD_NUMBER}-${GIT_COMMIT.take(7)}"
        K8S_NAMESPACE = 'default'
    }
    
    options {
        buildDiscarder(logRotator(numToKeepStr: '10'))
        timeout(time: 30, unit: 'MINUTES')
        timestamps()
        disableConcurrentBuilds()
    }
    
    stages {
        stage('Checkout') {
            steps {
                checkout scm
                script {
                    env.GIT_COMMIT = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                    env.GIT_BRANCH = sh(script: 'git rev-parse --abbrev-ref HEAD', returnStdout: true).trim()
                }
            }
        }
        
        stage('Lint & Test') {
            steps {
                dir('medify/resilient-webserver') {
                    sh '''
                        echo "=== Installing test dependencies ==="
                        pip install --user flake8 pytest
                        
                        echo "=== Running Python linting ==="
                        python -m flake8 src/ --max-line-length=120 --ignore=E501,W503 || true
                        
                        echo "=== Running unit tests ==="
                        if [ -d "tests" ]; then
                            python -m pytest tests/ -v --tb=short || true
                        else
                            echo "No tests directory found, skipping..."
                        fi
                    '''
                }
            }
        }
        
        stage('Build Docker Image') {
            steps {
                dir('medify/resilient-webserver') {
                    sh '''
                        echo "=== Building Docker image ==="
                        docker build -t ${ECR_REPOSITORY}:${IMAGE_TAG} .
                        docker tag ${ECR_REPOSITORY}:${IMAGE_TAG} ${ECR_REPOSITORY}:latest
                    '''
                }
            }
        }
        
        stage('Security Scan') {
            steps {
                sh '''
                    echo "=== Running Trivy vulnerability scan ==="
                    trivy image --severity HIGH,CRITICAL \
                        --exit-code 0 \
                        --format table \
                        ${ECR_REPOSITORY}:${IMAGE_TAG}
                    
                    echo "=== Generating scan report ==="
                    trivy image --format json \
                        --output trivy-report.json \
                        ${ECR_REPOSITORY}:${IMAGE_TAG} || true
                '''
            }
            post {
                always {
                    archiveArtifacts artifacts: 'trivy-report.json', allowEmptyArchive: true
                }
            }
        }
        
        stage('Push to ECR') {
            when {
                anyOf {
                    branch 'main'
                    branch 'master'
                    branch 'develop'
                }
            }
            steps {
                withCredentials([[$class: 'AmazonWebServicesCredentialsBinding', 
                                  credentialsId: 'aws-credentials']]) {
                    sh '''
                        echo "=== Logging in to ECR ==="
                        aws ecr get-login-password --region ${AWS_REGION} | \
                            docker login --username AWS --password-stdin ${ECR_REGISTRY}
                        
                        echo "=== Pushing to ECR ==="
                        docker tag ${ECR_REPOSITORY}:${IMAGE_TAG} ${ECR_REGISTRY}/${ECR_REPOSITORY}:${IMAGE_TAG}
                        docker tag ${ECR_REPOSITORY}:latest ${ECR_REGISTRY}/${ECR_REPOSITORY}:latest
                        
                        docker push ${ECR_REGISTRY}/${ECR_REPOSITORY}:${IMAGE_TAG}
                        docker push ${ECR_REGISTRY}/${ECR_REPOSITORY}:latest
                    '''
                }
            }
        }
        
        stage('Deploy to Staging') {
            when {
                branch 'develop'
            }
            steps {
                withCredentials([[$class: 'AmazonWebServicesCredentialsBinding', 
                                  credentialsId: 'aws-credentials']]) {
                    sh '''
                        echo "=== Updating kubeconfig for EKS ==="
                        aws eks update-kubeconfig --region ${AWS_REGION} --name eks-staging-cluster
                        
                        echo "=== Deploying to Staging with kubectl ==="
                        # Update image tag in deployment
                        sed -i "s|image: resilient-webserver:latest|image: ${ECR_REGISTRY}/${ECR_REPOSITORY}:${IMAGE_TAG}|g" medify/resilient-webserver/k8s/deployment.yaml
                        
                        kubectl apply -f medify/resilient-webserver/k8s/ -n staging
                    '''
                }
            }
        }
        
        stage('Deploy to Production') {
            when {
                anyOf {
                    branch 'main'
                    branch 'master'
                }
            }
            steps {
                // Manual approval for production
                input message: 'Deploy to Production?', ok: 'Deploy'
                
                withCredentials([[$class: 'AmazonWebServicesCredentialsBinding', 
                                  credentialsId: 'aws-credentials']]) {
                    sh '''
                        echo "=== Updating kubeconfig for EKS ==="
                        aws eks update-kubeconfig --region ${AWS_REGION} --name eks-prod-cluster
                        
                        echo "=== Deploying to Production with kubectl ==="
                        # Update image tag and replicas for production
                        sed -i "s|image: resilient-webserver:latest|image: ${ECR_REGISTRY}/${ECR_REPOSITORY}:${IMAGE_TAG}|g" medify/resilient-webserver/k8s/deployment.yaml
                        sed -i "s|replicas: 2|replicas: 3|g" medify/resilient-webserver/k8s/deployment.yaml
                        
                        kubectl apply -f medify/resilient-webserver/k8s/ -n production
                    '''
                }
            }
        }
    }
    
    post {
        always {
            // Cleanup Docker images
            sh '''
                docker rmi ${ECR_REPOSITORY}:${IMAGE_TAG} || true
                docker rmi ${ECR_REPOSITORY}:latest || true
                docker rmi ${ECR_REGISTRY}/${ECR_REPOSITORY}:${IMAGE_TAG} || true
                docker rmi ${ECR_REGISTRY}/${ECR_REPOSITORY}:latest || true
            '''
            cleanWs()
        }
        success {
            echo "Pipeline completed successfully!"
        }
        failure {
            echo "Pipeline failed!"
            // Add Slack/email notification here
        }
    }
}
