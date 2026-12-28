pipeline {
    agent any

    environment {
        AWS_REGION   = 'ap-south-1'
        AWS_ACCOUNT  = '867780402157'
        ECR_REPO     = 'apnacircle-api'
        ECR_REGISTRY = "${AWS_ACCOUNT}.dkr.ecr.${AWS_REGION}.amazonaws.com"
        IMAGE_TAG    = "${env.BUILD_NUMBER}"
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Build Docker Image') {
            steps {
                sh "docker build -t ${ECR_REPO}:${IMAGE_TAG} ./backend"
                sh "docker tag ${ECR_REPO}:${IMAGE_TAG} ${ECR_REGISTRY}/${ECR_REPO}:${IMAGE_TAG}"
                sh "docker tag ${ECR_REPO}:${IMAGE_TAG} ${ECR_REGISTRY}/${ECR_REPO}:latest"
            }
        }

        stage('Push to AWS ECR') {
            steps {
                withCredentials([
                    string(credentialsId: 'aws-access-key-id', variable: 'AWS_ACCESS_KEY_ID'),
                    string(credentialsId: 'aws-secret-access-key', variable: 'AWS_SECRET_ACCESS_KEY')
                ]) {
                    sh '''
                        aws ecr get-login-password --region ${AWS_REGION} | \
                          docker login --username AWS --password-stdin ${ECR_REGISTRY}
                        docker push ${ECR_REGISTRY}/${ECR_REPO}:${IMAGE_TAG}
                        docker push ${ECR_REGISTRY}/${ECR_REPO}:latest
                    '''
                }
            }
        }

        stage('Deploy to EC2 k3s') {
            steps {
                withCredentials([
                    string(credentialsId: 'aws-access-key-id', variable: 'AWS_ACCESS_KEY_ID'),
                    string(credentialsId: 'aws-secret-access-key', variable: 'AWS_SECRET_ACCESS_KEY')
                ]) {
                    sh '''
                        # 1. Fetch a fresh 12-hour AWS ECR login token
                        ECR_PASS=$(aws ecr get-login-password --region ap-south-1)
        
                        # 2. Refresh the ecr-cred Secret in EC2 k3s (idempotent: creates or updates)
                        kubectl create secret docker-registry ecr-cred \
                            --docker-server=867780402157.dkr.ecr.ap-south-1.amazonaws.com \
                            --docker-username=AWS \
                            --docker-password="${ECR_PASS}" \
                            -n apnacircle \
                            --dry-run=client -o yaml | kubectl apply -f -
        
                        # 3. Ensure default ServiceAccount uses ecr-cred
                        kubectl patch serviceaccount default -n apnacircle \
                            -p '{"imagePullSecrets": [{"name": "ecr-cred"}]}'
        
                        # 4. Roll out the new image and wait until healthy
                        kubectl set image deployment/api \
                            api=867780402157.dkr.ecr.ap-south-1.amazonaws.com/apnacircle-api:${BUILD_NUMBER} \
                            -n apnacircle
                        kubectl rollout status deployment/api -n apnacircle --timeout=120s
                    '''
                }
            }
        }

    }

    post {
        success {
            echo "Deployed ${ECR_REGISTRY}/${ECR_REPO}:${IMAGE_TAG} to EC2 k3s!"
        }
        failure {
            echo "Pipeline failed — check the console output above."
        }
    }
}