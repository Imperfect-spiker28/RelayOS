pipeline {
  agent any
  stages {
    stage('RelayOS') {
      steps { sh 'pip install -e . pytest && pytest -q' }
    }
  }
}
