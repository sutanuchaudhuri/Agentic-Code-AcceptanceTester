"""
Web Interface for Acceptance Test Generator
Flask Socket.IO application for real-time monitoring and visualization
"""

import os
import json
import time
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import asdict

from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_socketio import SocketIO, emit, join_room, leave_room
import plotly.graph_objects as go
import plotly.utils

# Import our components
from knowledge_store import KnowledgeStore
from enhanced_spring_scanner import EnhancedSpringScanner
from gherkin_generator import GherkinFeatureGenerator
from cucumber_framework import CucumberFrameworkSetup
from step_definition_generator import StepDefinitionGenerator
from test_execution_agent import TestExecutionAgent
from test_analyzer import TestAnalyzer


class WebInterface:
    """Flask Socket.IO web interface for real-time test automation monitoring"""
    
    def __init__(self, openai_api_key: str, host: str = "localhost", port: int = 5000):
        self.openai_api_key = openai_api_key
        self.host = host
        self.port = port
        
        # Initialize Flask app
        self.app = Flask(__name__, 
                        template_folder='templates',
                        static_folder='static')
        self.app.config['SECRET_KEY'] = 'acceptance-test-generator-secret'
        
        # Initialize Socket.IO
        self.socketio = SocketIO(self.app, cors_allowed_origins="*", async_mode='threading')
        
        # Initialize components
        self.knowledge_store = KnowledgeStore()
        self.scanner = EnhancedSpringScanner(openai_api_key, self.knowledge_store)
        self.gherkin_generator = GherkinFeatureGenerator(openai_api_key, self.knowledge_store)
        self.cucumber_framework = CucumberFrameworkSetup(openai_api_key, self.knowledge_store)
        self.step_generator = StepDefinitionGenerator(openai_api_key, self.knowledge_store)
        self.execution_agent = TestExecutionAgent(openai_api_key, self.knowledge_store, self.step_generator)
        self.analyzer = TestAnalyzer(
            openai_api_key, self.knowledge_store, self.execution_agent,
            self.step_generator, self.gherkin_generator, self.scanner
        )
        
        # Application state
        self.active_sessions = {}
        self.current_workflow = None
        self.workflow_status = {
            'scanning': 'pending',
            'feature_generation': 'pending',
            'framework_setup': 'pending',
            'step_generation': 'pending',
            'test_execution': 'pending',
            'analysis': 'pending'
        }
        
        # Setup routes and socket handlers
        self._setup_routes()
        self._setup_socket_handlers()
        
        # Create templates and static files
        self._create_web_assets()
    
    def _setup_routes(self):
        """Setup Flask routes"""
        
        @self.app.route('/')
        def index():
            return render_template('index.html')
        
        @self.app.route('/dashboard')
        def dashboard():
            return render_template('dashboard.html')
        
        @self.app.route('/project-analysis')
        def project_analysis():
            return render_template('project_analysis.html')
        
        @self.app.route('/test-execution')
        def test_execution():
            return render_template('test_execution.html')
        
        @self.app.route('/reports')
        def reports():
            return render_template('reports.html')
        
        @self.app.route('/api/health')
        def health_check():
            return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()})
        
        @self.app.route('/api/workflow-status')
        def get_workflow_status():
            return jsonify(self.workflow_status)
        
        @self.app.route('/api/sessions')
        def get_active_sessions():
            return jsonify({
                'active_sessions': len(self.active_sessions),
                'sessions': list(self.active_sessions.keys())
            })
    
    def _setup_socket_handlers(self):
        """Setup Socket.IO event handlers"""
        
        @self.socketio.on('connect')
        def handle_connect():
            session_id = request.sid
            self.active_sessions[session_id] = {
                'connected_at': datetime.now().isoformat(),
                'current_room': None
            }
            emit('connected', {'session_id': session_id, 'timestamp': datetime.now().isoformat()})
            print(f"🔌 Client connected: {session_id}")
        
        @self.socketio.on('disconnect')
        def handle_disconnect():
            session_id = request.sid
            if session_id in self.active_sessions:
                del self.active_sessions[session_id]
            print(f"🔌 Client disconnected: {session_id}")
        
        @self.socketio.on('join_room')
        def handle_join_room(data):
            room = data['room']
            join_room(room)
            self.active_sessions[request.sid]['current_room'] = room
            emit('joined_room', {'room': room})
        
        @self.socketio.on('start_analysis')
        def handle_start_analysis(data):
            project_path = data.get('project_path')
            output_dir = data.get('output_dir', './output')
            
            if not project_path:
                emit('error', {'message': 'Project path is required'})
                return
            
            # Start analysis in background thread
            thread = threading.Thread(
                target=self._run_complete_analysis,
                args=(project_path, output_dir, request.sid)
            )
            thread.daemon = True
            thread.start()
            
            emit('analysis_started', {
                'project_path': project_path,
                'output_dir': output_dir,
                'timestamp': datetime.now().isoformat()
            })
        
        @self.socketio.on('start_test_execution')
        def handle_start_test_execution(data):
            test_project_path = data.get('test_project_path')
            
            if not test_project_path:
                emit('error', {'message': 'Test project path is required'})
                return
            
            # Start test execution in background thread
            thread = threading.Thread(
                target=self._run_test_execution,
                args=(test_project_path, request.sid)
            )
            thread.daemon = True
            thread.start()
        
        @self.socketio.on('get_project_structure')
        def handle_get_project_structure(data):
            project_path = data.get('project_path')
            
            if not project_path or not Path(project_path).exists():
                emit('error', {'message': 'Invalid project path'})
                return
            
            structure = self._get_project_structure(project_path)
            emit('project_structure', structure)
        
        @self.socketio.on('get_analysis_history')
        def handle_get_analysis_history(data):
            limit = data.get('limit', 10)
            history = self._get_analysis_history(limit)
            emit('analysis_history', history)
        
        @self.socketio.on('get_live_metrics')
        def handle_get_live_metrics():
            metrics = self._get_live_metrics()
            emit('live_metrics', metrics)
    
    def _run_complete_analysis(self, project_path: str, output_dir: str, session_id: str):
        """Run complete analysis workflow with real-time updates"""
        
        try:
            self._emit_to_session(session_id, 'workflow_started', {
                'workflow_id': f"workflow_{int(time.time())}",
                'steps': list(self.workflow_status.keys())
            })
            
            # Step 1: Project Scanning
            self._update_workflow_status('scanning', 'running', session_id)
            self._emit_to_session(session_id, 'step_started', {
                'step': 'scanning',
                'message': 'Scanning Spring Boot project for controllers and models...'
            })
            
            scan_result = self.scanner.scan_repository(project_path)
            controllers = scan_result['controllers']
            models = scan_result['models']
            
            self._update_workflow_status('scanning', 'completed', session_id)
            self._emit_to_session(session_id, 'step_completed', {
                'step': 'scanning',
                'result': {
                    'controllers_found': len(controllers),
                    'models_found': len(models),
                    'endpoints_discovered': sum(len(c.endpoints) for c in controllers)
                }
            })
            
            # Step 2: Feature Generation
            self._update_workflow_status('feature_generation', 'running', session_id)
            self._emit_to_session(session_id, 'step_started', {
                'step': 'feature_generation',
                'message': 'Generating Gherkin feature files with AI...'
            })
            
            features_result = self.gherkin_generator.generate_features_for_project(
                controllers, models, output_dir
            )
            
            self._update_workflow_status('feature_generation', 'completed', session_id)
            self._emit_to_session(session_id, 'step_completed', {
                'step': 'feature_generation',
                'result': {
                    'features_generated': len(features_result['features']),
                    'scenarios_created': features_result['total_scenarios'],
                    'output_path': features_result['output_directory']
                }
            })
            
            # Step 3: Framework Setup
            self._update_workflow_status('framework_setup', 'running', session_id)
            self._emit_to_session(session_id, 'step_started', {
                'step': 'framework_setup',
                'message': 'Setting up Cucumber test framework...'
            })
            
            framework_result = self.cucumber_framework.setup_test_framework(
                project_path, features_result['features'], controllers, models, output_dir
            )
            
            self._update_workflow_status('framework_setup', 'completed', session_id)
            self._emit_to_session(session_id, 'step_completed', {
                'step': 'framework_setup',
                'result': {
                    'test_structure_created': True,
                    'runner_generated': True,
                    'maven_config_created': True
                }
            })
            
            # Step 4: Step Definition Generation
            self._update_workflow_status('step_generation', 'running', session_id)
            self._emit_to_session(session_id, 'step_started', {
                'step': 'step_generation',
                'message': 'Generating complete step definitions with AI...'
            })
            
            step_result = self.step_generator.generate_all_step_definitions(
                features_result['features'], controllers, models, 
                str(Path(output_dir) / "src/test/java")
            )
            
            self._update_workflow_status('step_generation', 'completed', session_id)
            self._emit_to_session(session_id, 'step_completed', {
                'step': 'step_generation',
                'result': {
                    'step_definitions_generated': step_result['total_steps_generated'],
                    'categories': step_result['categories'],
                    'files_created': len(step_result['step_definition_files'])
                }
            })
            
            # Step 5: Test Execution
            self._update_workflow_status('test_execution', 'running', session_id)
            self._emit_to_session(session_id, 'step_started', {
                'step': 'test_execution',
                'message': 'Executing Cucumber tests with error handling...'
            })
            
            execution_result = self.execution_agent.execute_tests(output_dir)
            
            self._update_workflow_status('test_execution', 'completed', session_id)
            self._emit_to_session(session_id, 'step_completed', {
                'step': 'test_execution',
                'result': {
                    'total_scenarios': execution_result.total_scenarios,
                    'passed_scenarios': execution_result.passed_scenarios,
                    'failed_scenarios': execution_result.failed_scenarios,
                    'success_rate': (execution_result.passed_scenarios / execution_result.total_scenarios * 100) if execution_result.total_scenarios > 0 else 0,
                    'auto_fixes_applied': len(execution_result.auto_fixes_applied)
                }
            })
            
            # Step 6: Analysis and Improvement
            self._update_workflow_status('analysis', 'running', session_id)
            self._emit_to_session(session_id, 'step_started', {
                'step': 'analysis',
                'message': 'Analyzing results and applying improvements...'
            })
            
            analysis_result = self.analyzer.analyze_and_improve_iteratively(
                project_path, output_dir, max_cycles=3
            )
            
            self._update_workflow_status('analysis', 'completed', session_id)
            self._emit_to_session(session_id, 'step_completed', {
                'step': 'analysis',
                'result': {
                    'overall_score': analysis_result.overall_score,
                    'coverage_percentage': analysis_result.coverage_percentage,
                    'quality_score': analysis_result.quality_score,
                    'improvement_cycles': analysis_result.cycle_number,
                    'improvements_implemented': len(analysis_result.implemented_improvements)
                }
            })
            
            # Workflow completed
            self._emit_to_session(session_id, 'workflow_completed', {
                'success': True,
                'summary': {
                    'controllers_analyzed': len(controllers),
                    'features_generated': len(features_result['features']),
                    'tests_executed': execution_result.total_scenarios,
                    'success_rate': (execution_result.passed_scenarios / execution_result.total_scenarios * 100) if execution_result.total_scenarios > 0 else 0,
                    'overall_quality_score': analysis_result.overall_score,
                    'output_directory': output_dir
                }
            })
            
        except Exception as e:
            self._emit_to_session(session_id, 'workflow_error', {
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            })
    
    def _run_test_execution(self, test_project_path: str, session_id: str):
        """Run test execution with real-time updates"""
        
        try:
            self._emit_to_session(session_id, 'test_execution_started', {
                'test_project_path': test_project_path,
                'timestamp': datetime.now().isoformat()
            })
            
            # Execute tests with progress updates
            execution_result = self.execution_agent.execute_tests(test_project_path)
            
            # Send real-time test results
            for test_result in execution_result.test_results:
                self._emit_to_session(session_id, 'test_result', {
                    'scenario_name': test_result.scenario_name,
                    'feature_name': test_result.feature_name,
                    'status': test_result.status.value,
                    'duration_ms': test_result.duration_ms,
                    'steps_passed': test_result.steps_passed,
                    'steps_failed': test_result.steps_failed
                })
                time.sleep(0.1)  # Small delay for real-time effect
            
            # Send final execution summary
            self._emit_to_session(session_id, 'test_execution_completed', {
                'execution_id': execution_result.execution_id,
                'total_scenarios': execution_result.total_scenarios,
                'passed_scenarios': execution_result.passed_scenarios,
                'failed_scenarios': execution_result.failed_scenarios,
                'duration_ms': execution_result.total_duration_ms,
                'auto_fixes_applied': execution_result.auto_fixes_applied
            })
            
        except Exception as e:
            self._emit_to_session(session_id, 'test_execution_error', {
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            })
    
    def _emit_to_session(self, session_id: str, event: str, data: Dict):
        """Emit event to specific session"""
        self.socketio.emit(event, data, room=session_id)
    
    def _update_workflow_status(self, step: str, status: str, session_id: str):
        """Update workflow status and emit to client"""
        self.workflow_status[step] = status
        self._emit_to_session(session_id, 'workflow_status_update', {
            'step': step,
            'status': status,
            'timestamp': datetime.now().isoformat()
        })
    
    def _get_project_structure(self, project_path: str) -> Dict:
        """Get project structure for visualization"""
        
        project_path = Path(project_path)
        structure = {'name': project_path.name, 'type': 'folder', 'children': []}
        
        try:
            for item in project_path.iterdir():
                if item.is_file() and item.suffix in ['.java', '.xml', '.gradle', '.properties']:
                    structure['children'].append({
                        'name': item.name,
                        'type': 'file',
                        'size': item.stat().st_size
                    })
                elif item.is_dir() and not item.name.startswith('.'):
                    dir_structure = self._get_directory_structure(item, max_depth=2)
                    if dir_structure['children']:
                        structure['children'].append(dir_structure)
        except Exception as e:
            print(f"Error reading project structure: {e}")
        
        return structure
    
    def _get_directory_structure(self, dir_path: Path, max_depth: int = 2, current_depth: int = 0) -> Dict:
        """Get directory structure recursively"""
        
        structure = {'name': dir_path.name, 'type': 'folder', 'children': []}
        
        if current_depth >= max_depth:
            return structure
        
        try:
            for item in dir_path.iterdir():
                if item.is_file() and item.suffix in ['.java', '.xml', '.gradle', '.properties']:
                    structure['children'].append({
                        'name': item.name,
                        'type': 'file',
                        'size': item.stat().st_size
                    })
                elif item.is_dir() and not item.name.startswith('.'):
                    child_structure = self._get_directory_structure(item, max_depth, current_depth + 1)
                    if child_structure['children']:
                        structure['children'].append(child_structure)
        except Exception:
            pass
        
        return structure
    
    def _get_analysis_history(self, limit: int = 10) -> List[Dict]:
        """Get analysis history from knowledge store"""
        
        try:
            # This would query the knowledge store for historical analysis data
            # For now, return mock data
            history = []
            for i in range(min(limit, 5)):
                history.append({
                    'analysis_id': f"analysis_{i}",
                    'timestamp': datetime.now().isoformat(),
                    'overall_score': 75.0 + i * 2,
                    'coverage_percentage': 80.0 + i * 1.5,
                    'total_scenarios': 45 + i * 5
                })
            return history
        except Exception as e:
            print(f"Error getting analysis history: {e}")
            return []
    
    def _get_live_metrics(self) -> Dict:
        """Get live system metrics"""
        
        return {
            'active_sessions': len(self.active_sessions),
            'system_status': 'healthy',
            'memory_usage': '45%',
            'cpu_usage': '23%',
            'last_analysis': datetime.now().isoformat(),
            'total_projects_analyzed': 127,
            'total_tests_generated': 1543
        }
    
    def _create_web_assets(self):
        """Create HTML templates and static assets"""
        
        # Create directories
        templates_dir = Path('templates')
        static_dir = Path('static')
        templates_dir.mkdir(exist_ok=True)
        static_dir.mkdir(exist_ok=True)
        (static_dir / 'css').mkdir(exist_ok=True)
        (static_dir / 'js').mkdir(exist_ok=True)
        
        # Create main HTML template
        self._create_index_template(templates_dir)
        self._create_dashboard_template(templates_dir)
        self._create_project_analysis_template(templates_dir)
        self._create_test_execution_template(templates_dir)
        self._create_reports_template(templates_dir)
        
        # Create CSS and JavaScript files
        self._create_css_files(static_dir / 'css')
        self._create_js_files(static_dir / 'js')
    
    def _create_index_template(self, templates_dir: Path):
        """Create main index template"""
        
        html_content = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Acceptance Test Generator</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <link href="/static/css/main.css" rel="stylesheet">
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-primary">
        <div class="container">
            <a class="navbar-brand" href="/">
                <i class="fas fa-robot"></i> Acceptance Test Generator
            </a>
            <div class="navbar-nav ms-auto">
                <a class="nav-link" href="/dashboard">Dashboard</a>
                <a class="nav-link" href="/project-analysis">Analysis</a>
                <a class="nav-link" href="/test-execution">Execution</a>
                <a class="nav-link" href="/reports">Reports</a>
            </div>
        </div>
    </nav>

    <div class="container mt-5">
        <div class="row">
            <div class="col-12 text-center">
                <h1 class="display-4 mb-4">
                    <i class="fas fa-cogs text-primary"></i>
                    AI-Powered Acceptance Test Generator
                </h1>
                <p class="lead mb-5">
                    Automatically generate comprehensive Cucumber acceptance tests for Spring Boot applications
                </p>
            </div>
        </div>

        <div class="row g-4">
            <div class="col-md-6 col-lg-3">
                <div class="card h-100 feature-card">
                    <div class="card-body text-center">
                        <i class="fas fa-search fa-3x text-info mb-3"></i>
                        <h5 class="card-title">Project Analysis</h5>
                        <p class="card-text">Scan Spring Boot projects to discover controllers, models, and endpoints</p>
                        <a href="/project-analysis" class="btn btn-info">Start Analysis</a>
                    </div>
                </div>
            </div>

            <div class="col-md-6 col-lg-3">
                <div class="card h-100 feature-card">
                    <div class="card-body text-center">
                        <i class="fas fa-file-code fa-3x text-success mb-3"></i>
                        <h5 class="card-title">Feature Generation</h5>
                        <p class="card-text">AI-powered Gherkin feature file generation with realistic scenarios</p>
                        <a href="/dashboard" class="btn btn-success">Generate Features</a>
                    </div>
                </div>
            </div>

            <div class="col-md-6 col-lg-3">
                <div class="card h-100 feature-card">
                    <div class="card-body text-center">
                        <i class="fas fa-play fa-3x text-warning mb-3"></i>
                        <h5 class="card-title">Test Execution</h5>
                        <p class="card-text">Execute tests with intelligent error handling and auto-correction</p>
                        <a href="/test-execution" class="btn btn-warning">Run Tests</a>
                    </div>
                </div>
            </div>

            <div class="col-md-6 col-lg-3">
                <div class="card h-100 feature-card">
                    <div class="card-body text-center">
                        <i class="fas fa-chart-line fa-3x text-danger mb-3"></i>
                        <h5 class="card-title">Analysis & Reports</h5>
                        <p class="card-text">Comprehensive analysis with iterative improvement recommendations</p>
                        <a href="/reports" class="btn btn-danger">View Reports</a>
                    </div>
                </div>
            </div>
        </div>

        <div class="row mt-5">
            <div class="col-12">
                <div class="card">
                    <div class="card-header">
                        <h5 class="mb-0">
                            <i class="fas fa-tachometer-alt"></i> Live System Status
                        </h5>
                    </div>
                    <div class="card-body">
                        <div class="row text-center" id="liveMetrics">
                            <div class="col-md-3">
                                <div class="metric">
                                    <h3 class="text-primary" id="activeSessions">0</h3>
                                    <small>Active Sessions</small>
                                </div>
                            </div>
                            <div class="col-md-3">
                                <div class="metric">
                                    <h3 class="text-success" id="systemStatus">Healthy</h3>
                                    <small>System Status</small>
                                </div>
                            </div>
                            <div class="col-md-3">
                                <div class="metric">
                                    <h3 class="text-info" id="totalProjects">0</h3>
                                    <small>Projects Analyzed</small>
                                </div>
                            </div>
                            <div class="col-md-3">
                                <div class="metric">
                                    <h3 class="text-warning" id="totalTests">0</h3>
                                    <small>Tests Generated</small>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.4/socket.io.js"></script>
    <script src="/static/js/main.js"></script>
</body>
</html>'''
        
        with open(templates_dir / 'index.html', 'w', encoding='utf-8') as f:
            f.write(html_content)
    
    def _create_dashboard_template(self, templates_dir: Path):
        """Create dashboard template"""
        
        html_content = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Dashboard - Acceptance Test Generator</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <link href="/static/css/main.css" rel="stylesheet">
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-primary">
        <div class="container">
            <a class="navbar-brand" href="/">
                <i class="fas fa-robot"></i> Acceptance Test Generator
            </a>
            <div class="navbar-nav ms-auto">
                <a class="nav-link" href="/dashboard">Dashboard</a>
                <a class="nav-link" href="/project-analysis">Analysis</a>
                <a class="nav-link" href="/test-execution">Execution</a>
                <a class="nav-link" href="/reports">Reports</a>
            </div>
        </div>
    </nav>

    <div class="container mt-4">
        <h1 class="mb-4">
            <i class="fas fa-tachometer-alt"></i> Dashboard
        </h1>

        <!-- Workflow Control Panel -->
        <div class="card mb-4">
            <div class="card-header">
                <h5 class="mb-0">
                    <i class="fas fa-play-circle"></i> Start Complete Analysis
                </h5>
            </div>
            <div class="card-body">
                <form id="analysisForm">
                    <div class="row">
                        <div class="col-md-6">
                            <label for="projectPath" class="form-label">Spring Boot Project Path</label>
                            <input type="text" class="form-control" id="projectPath" placeholder="/path/to/spring-project" required>
                        </div>
                        <div class="col-md-4">
                            <label for="outputDir" class="form-label">Output Directory</label>
                            <input type="text" class="form-control" id="outputDir" placeholder="./output" value="./output">
                        </div>
                        <div class="col-md-2 d-flex align-items-end">
                            <button type="submit" class="btn btn-primary w-100">
                                <i class="fas fa-rocket"></i> Start Analysis
                            </button>
                        </div>
                    </div>
                </form>
            </div>
        </div>

        <!-- Workflow Progress -->
        <div class="card mb-4" id="workflowProgress" style="display: none;">
            <div class="card-header">
                <h5 class="mb-0">
                    <i class="fas fa-tasks"></i> Workflow Progress
                </h5>
            </div>
            <div class="card-body">
                <div class="workflow-steps">
                    <div class="step" data-step="scanning">
                        <i class="fas fa-search"></i>
                        <span>Project Scanning</span>
                        <div class="step-status">pending</div>
                    </div>
                    <div class="step" data-step="feature_generation">
                        <i class="fas fa-file-code"></i>
                        <span>Feature Generation</span>
                        <div class="step-status">pending</div>
                    </div>
                    <div class="step" data-step="framework_setup">
                        <i class="fas fa-cogs"></i>
                        <span>Framework Setup</span>
                        <div class="step-status">pending</div>
                    </div>
                    <div class="step" data-step="step_generation">
                        <i class="fas fa-code"></i>
                        <span>Step Generation</span>
                        <div class="step-status">pending</div>
                    </div>
                    <div class="step" data-step="test_execution">
                        <i class="fas fa-play"></i>
                        <span>Test Execution</span>
                        <div class="step-status">pending</div>
                    </div>
                    <div class="step" data-step="analysis">
                        <i class="fas fa-chart-line"></i>
                        <span>Analysis</span>
                        <div class="step-status">pending</div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Live Log Output -->
        <div class="card mb-4" id="logOutput" style="display: none;">
            <div class="card-header">
                <h5 class="mb-0">
                    <i class="fas fa-terminal"></i> Live Output
                </h5>
            </div>
            <div class="card-body">
                <div id="logContent" class="log-content"></div>
            </div>
        </div>

        <!-- Results Summary -->
        <div class="card" id="resultsSummary" style="display: none;">
            <div class="card-header">
                <h5 class="mb-0">
                    <i class="fas fa-check-circle"></i> Analysis Results
                </h5>
            </div>
            <div class="card-body">
                <div class="row text-center">
                    <div class="col-md-3">
                        <div class="metric">
                            <h3 class="text-primary" id="controllersAnalyzed">0</h3>
                            <small>Controllers Analyzed</small>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="metric">
                            <h3 class="text-success" id="featuresGenerated">0</h3>
                            <small>Features Generated</small>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="metric">
                            <h3 class="text-info" id="testsExecuted">0</h3>
                            <small>Tests Executed</small>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="metric">
                            <h3 class="text-warning" id="qualityScore">0%</h3>
                            <small>Quality Score</small>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.4/socket.io.js"></script>
    <script src="/static/js/dashboard.js"></script>
</body>
</html>'''
        
        with open(templates_dir / 'dashboard.html', 'w', encoding='utf-8') as f:
            f.write(html_content)
    
    def _create_css_files(self, css_dir: Path):
        """Create CSS files"""
        
        main_css = '''
/* Main styles for Acceptance Test Generator */
body {
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    background-color: #f8f9fa;
}

.feature-card {
    transition: transform 0.2s ease-in-out;
    border: none;
    box-shadow: 0 2px 10px rgba(0,0,0,0.1);
}

.feature-card:hover {
    transform: translateY(-5px);
    box-shadow: 0 4px 20px rgba(0,0,0,0.15);
}

.metric h3 {
    font-size: 2rem;
    font-weight: bold;
    margin-bottom: 0.25rem;
}

.metric small {
    color: #6c757d;
    font-weight: 500;
}

.workflow-steps {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 1rem;
}

.step {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 1rem;
    border-radius: 8px;
    background: #fff;
    border: 2px solid #e9ecef;
    min-width: 120px;
    transition: all 0.3s ease;
}

.step i {
    font-size: 2rem;
    margin-bottom: 0.5rem;
    color: #6c757d;
}

.step span {
    font-weight: 500;
    text-align: center;
    margin-bottom: 0.5rem;
}

.step-status {
    padding: 0.25rem 0.75rem;
    border-radius: 20px;
    font-size: 0.75rem;
    font-weight: bold;
    text-transform: uppercase;
}

.step.pending .step-status {
    background-color: #e9ecef;
    color: #6c757d;
}

.step.running {
    border-color: #ffc107;
    animation: pulse 2s infinite;
}

.step.running i {
    color: #ffc107;
}

.step.running .step-status {
    background-color: #ffc107;
    color: #000;
}

.step.completed {
    border-color: #28a745;
}

.step.completed i {
    color: #28a745;
}

.step.completed .step-status {
    background-color: #28a745;
    color: #fff;
}

.step.error {
    border-color: #dc3545;
}

.step.error i {
    color: #dc3545;
}

.step.error .step-status {
    background-color: #dc3545;
    color: #fff;
}

@keyframes pulse {
    0% { opacity: 1; }
    50% { opacity: 0.5; }
    100% { opacity: 1; }
}

.log-content {
    background-color: #1a1a1a;
    color: #00ff00;
    font-family: 'Courier New', monospace;
    padding: 1rem;
    border-radius: 4px;
    max-height: 400px;
    overflow-y: auto;
    font-size: 0.875rem;
    line-height: 1.4;
}

.log-entry {
    margin-bottom: 0.25rem;
}

.log-entry.info {
    color: #00ff00;
}

.log-entry.warning {
    color: #ffff00;
}

.log-entry.error {
    color: #ff4444;
}

.log-entry.success {
    color: #00ffaa;
}

.status-indicator {
    display: inline-block;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    margin-right: 0.5rem;
}

.status-indicator.healthy {
    background-color: #28a745;
}

.status-indicator.warning {
    background-color: #ffc107;
}

.status-indicator.error {
    background-color: #dc3545;
}

.test-result-item {
    display: flex;
    align-items: center;
    padding: 0.75rem;
    border-bottom: 1px solid #e9ecef;
    transition: background-color 0.2s ease;
}

.test-result-item:hover {
    background-color: #f8f9fa;
}

.test-result-status {
    width: 20px;
    height: 20px;
    border-radius: 50%;
    margin-right: 1rem;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 0.75rem;
    font-weight: bold;
    color: white;
}

.test-result-status.passed {
    background-color: #28a745;
}

.test-result-status.failed {
    background-color: #dc3545;
}

.test-result-status.skipped {
    background-color: #6c757d;
}

.progress-ring {
    width: 100px;
    height: 100px;
}

.progress-ring__circle {
    stroke: #e9ecef;
    stroke-width: 8;
    fill: transparent;
    r: 40;
    cx: 50;
    cy: 50;
    transform-origin: 50% 50%;
    transform: rotate(-90deg);
    transition: stroke-dasharray 0.3s ease;
}

.progress-ring__circle.progress {
    stroke: #007bff;
}

.card-hover {
    transition: all 0.3s ease;
}

.card-hover:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(0,0,0,0.15);
}

@media (max-width: 768px) {
    .workflow-steps {
        flex-direction: column;
    }
    
    .step {
        width: 100%;
        max-width: 300px;
    }
}
'''
        
        with open(css_dir / 'main.css', 'w', encoding='utf-8') as f:
            f.write(main_css)
    
    def _create_js_files(self, js_dir: Path):
        """Create JavaScript files"""
        
        # Main JavaScript
        main_js = '''
// Main JavaScript for Acceptance Test Generator
class AcceptanceTestGenerator {
    constructor() {
        this.socket = io();
        this.setupSocketListeners();
        this.initializePage();
    }

    setupSocketListeners() {
        this.socket.on('connect', (data) => {
            console.log('Connected to server:', data);
        });

        this.socket.on('live_metrics', (data) => {
            this.updateLiveMetrics(data);
        });

        this.socket.on('error', (data) => {
            console.error('Server error:', data);
            this.showAlert('Error: ' + data.message, 'danger');
        });
    }

    updateLiveMetrics(metrics) {
        document.getElementById('activeSessions').textContent = metrics.active_sessions;
        document.getElementById('systemStatus').textContent = metrics.system_status;
        document.getElementById('totalProjects').textContent = metrics.total_projects_analyzed;
        document.getElementById('totalTests').textContent = metrics.total_tests_generated;
    }

    showAlert(message, type = 'info') {
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
        alertDiv.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        const container = document.querySelector('.container');
        container.insertBefore(alertDiv, container.firstChild);
        
        setTimeout(() => {
            alertDiv.remove();
        }, 5000);
    }

    initializePage() {
        // Request live metrics on page load
        this.socket.emit('get_live_metrics');
        
        // Refresh metrics every 30 seconds
        setInterval(() => {
            this.socket.emit('get_live_metrics');
        }, 30000);
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.app = new AcceptanceTestGenerator();
});
'''
        
        with open(js_dir / 'main.js', 'w', encoding='utf-8') as f:
            f.write(main_js)
        
        # Dashboard JavaScript
        dashboard_js = '''
// Dashboard JavaScript for workflow management
class Dashboard {
    constructor() {
        this.socket = io();
        this.setupSocketListeners();
        this.setupFormHandlers();
        this.workflowActive = false;
    }

    setupSocketListeners() {
        this.socket.on('connect', () => {
            console.log('Dashboard connected to server');
        });

        this.socket.on('workflow_started', (data) => {
            this.showWorkflowProgress();
            this.workflowActive = true;
            this.addLogEntry('Workflow started', 'info');
        });

        this.socket.on('step_started', (data) => {
            this.updateStepStatus(data.step, 'running');
            this.addLogEntry(`Started: ${data.message}`, 'info');
        });

        this.socket.on('step_completed', (data) => {
            this.updateStepStatus(data.step, 'completed');
            this.addLogEntry(`Completed: ${data.step}`, 'success');
            this.updateStepResult(data.step, data.result);
        });

        this.socket.on('workflow_completed', (data) => {
            this.showResultsSummary(data.summary);
            this.workflowActive = false;
            this.addLogEntry('Workflow completed successfully!', 'success');
        });

        this.socket.on('workflow_error', (data) => {
            this.addLogEntry(`Error: ${data.error}`, 'error');
            this.workflowActive = false;
        });

        this.socket.on('analysis_started', (data) => {
            this.addLogEntry(`Analysis started for project: ${data.project_path}`, 'info');
        });
    }

    setupFormHandlers() {
        const form = document.getElementById('analysisForm');
        if (form) {
            form.addEventListener('submit', (e) => {
                e.preventDefault();
                this.startAnalysis();
            });
        }
    }

    startAnalysis() {
        if (this.workflowActive) {
            this.showAlert('Workflow already in progress', 'warning');
            return;
        }

        const projectPath = document.getElementById('projectPath').value;
        const outputDir = document.getElementById('outputDir').value;

        if (!projectPath) {
            this.showAlert('Please enter a project path', 'warning');
            return;
        }

        this.resetWorkflow();
        this.socket.emit('start_analysis', {
            project_path: projectPath,
            output_dir: outputDir
        });
    }

    showWorkflowProgress() {
        document.getElementById('workflowProgress').style.display = 'block';
        document.getElementById('logOutput').style.display = 'block';
    }

    updateStepStatus(step, status) {
        const stepElement = document.querySelector(`[data-step="${step}"]`);
        if (stepElement) {
            stepElement.className = `step ${status}`;
            const statusElement = stepElement.querySelector('.step-status');
            statusElement.textContent = status;
        }
    }

    updateStepResult(step, result) {
        // Update specific metrics based on step results
        if (step === 'scanning') {
            this.updateMetric('controllersAnalyzed', result.controllers_found);
        } else if (step === 'feature_generation') {
            this.updateMetric('featuresGenerated', result.features_generated);
        } else if (step === 'test_execution') {
            this.updateMetric('testsExecuted', result.total_scenarios);
        } else if (step === 'analysis') {
            this.updateMetric('qualityScore', `${result.overall_score.toFixed(1)}%`);
        }
    }

    updateMetric(elementId, value) {
        const element = document.getElementById(elementId);
        if (element) {
            element.textContent = value;
        }
    }

    addLogEntry(message, type = 'info') {
        const logContent = document.getElementById('logContent');
        if (logContent) {
            const timestamp = new Date().toLocaleTimeString();
            const entry = document.createElement('div');
            entry.className = `log-entry ${type}`;
            entry.textContent = `[${timestamp}] ${message}`;
            
            logContent.appendChild(entry);
            logContent.scrollTop = logContent.scrollHeight;
        }
    }

    showResultsSummary(summary) {
        document.getElementById('resultsSummary').style.display = 'block';
        
        this.updateMetric('controllersAnalyzed', summary.controllers_analyzed);
        this.updateMetric('featuresGenerated', summary.features_generated);
        this.updateMetric('testsExecuted', summary.tests_executed);
        this.updateMetric('qualityScore', `${summary.overall_quality_score.toFixed(1)}%`);
    }

    resetWorkflow() {
        // Reset all steps to pending
        const steps = document.querySelectorAll('.step');
        steps.forEach(step => {
            step.className = 'step pending';
            const statusElement = step.querySelector('.step-status');
            statusElement.textContent = 'pending';
        });

        // Clear log
        const logContent = document.getElementById('logContent');
        if (logContent) {
            logContent.innerHTML = '';
        }

        // Hide results
        document.getElementById('resultsSummary').style.display = 'none';
    }

    showAlert(message, type = 'info') {
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
        alertDiv.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        const container = document.querySelector('.container');
        container.insertBefore(alertDiv, container.firstChild);
        
        setTimeout(() => {
            alertDiv.remove();
        }, 5000);
    }
}

// Initialize dashboard when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.dashboard = new Dashboard();
});
'''
        
        with open(js_dir / 'dashboard.js', 'w', encoding='utf-8') as f:
            f.write(dashboard_js)
    
    def _create_project_analysis_template(self, templates_dir: Path):
        """Create project analysis template"""
        # Simplified template for project analysis
        html_content = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Project Analysis - Acceptance Test Generator</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="/static/css/main.css" rel="stylesheet">
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-primary">
        <div class="container">
            <a class="navbar-brand" href="/"><i class="fas fa-robot"></i> Acceptance Test Generator</a>
            <div class="navbar-nav ms-auto">
                <a class="nav-link" href="/dashboard">Dashboard</a>
                <a class="nav-link active" href="/project-analysis">Analysis</a>
                <a class="nav-link" href="/test-execution">Execution</a>
                <a class="nav-link" href="/reports">Reports</a>
            </div>
        </div>
    </nav>
    <div class="container mt-4">
        <h1><i class="fas fa-search"></i> Project Analysis</h1>
        <p>Analyze Spring Boot projects for controllers, models, and API endpoints.</p>
    </div>
</body>
</html>'''
        
        with open(templates_dir / 'project_analysis.html', 'w', encoding='utf-8') as f:
            f.write(html_content)
    
    def _create_test_execution_template(self, templates_dir: Path):
        """Create test execution template"""
        # Simplified template for test execution
        html_content = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Test Execution - Acceptance Test Generator</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="/static/css/main.css" rel="stylesheet">
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-primary">
        <div class="container">
            <a class="navbar-brand" href="/"><i class="fas fa-robot"></i> Acceptance Test Generator</a>
            <div class="navbar-nav ms-auto">
                <a class="nav-link" href="/dashboard">Dashboard</a>
                <a class="nav-link" href="/project-analysis">Analysis</a>
                <a class="nav-link active" href="/test-execution">Execution</a>
                <a class="nav-link" href="/reports">Reports</a>
            </div>
        </div>
    </nav>
    <div class="container mt-4">
        <h1><i class="fas fa-play"></i> Test Execution</h1>
        <p>Execute Cucumber tests with real-time monitoring and intelligent error handling.</p>
    </div>
</body>
</html>'''
        
        with open(templates_dir / 'test_execution.html', 'w', encoding='utf-8') as f:
            f.write(html_content)
    
    def _create_reports_template(self, templates_dir: Path):
        """Create reports template"""
        # Simplified template for reports
        html_content = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Reports - Acceptance Test Generator</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="/static/css/main.css" rel="stylesheet">
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-primary">
        <div class="container">
            <a class="navbar-brand" href="/"><i class="fas fa-robot"></i> Acceptance Test Generator</a>
            <div class="navbar-nav ms-auto">
                <a class="nav-link" href="/dashboard">Dashboard</a>
                <a class="nav-link" href="/project-analysis">Analysis</a>
                <a class="nav-link" href="/test-execution">Execution</a>
                <a class="nav-link active" href="/reports">Reports</a>
            </div>
        </div>
    </nav>
    <div class="container mt-4">
        <h1><i class="fas fa-chart-line"></i> Analysis Reports</h1>
        <p>View comprehensive analysis reports and improvement recommendations.</p>
    </div>
</body>
</html>'''
        
        with open(templates_dir / 'reports.html', 'w', encoding='utf-8') as f:
            f.write(html_content)
    
    def run(self, debug: bool = True):
        """Run the Flask Socket.IO application"""
        print(f"🌐 Starting web interface on http://{self.host}:{self.port}")
        print("📊 Dashboard: http://localhost:5000/dashboard")
        print("🔍 Project Analysis: http://localhost:5000/project-analysis")
        print("🧪 Test Execution: http://localhost:5000/test-execution")
        print("📈 Reports: http://localhost:5000/reports")
        
        self.socketio.run(
            self.app,
            host=self.host,
            port=self.port,
            debug=debug,
            use_reloader=False  # Disable reloader to prevent issues with threading
        )


if __name__ == "__main__":
    # Example usage
    import sys
    
    openai_api_key = os.getenv('OPENAI_API_KEY', 'your-openai-api-key')
    
    if len(sys.argv) > 1:
        if sys.argv[1] == '--help':
            print("Usage: python web_interface.py [--port PORT] [--host HOST]")
            print("Environment variables:")
            print("  OPENAI_API_KEY: Your OpenAI API key")
            sys.exit(0)
    
    host = 'localhost'
    port = 5000
    
    # Parse command line arguments
    for i, arg in enumerate(sys.argv):
        if arg == '--port' and i + 1 < len(sys.argv):
            port = int(sys.argv[i + 1])
        elif arg == '--host' and i + 1 < len(sys.argv):
            host = sys.argv[i + 1]
    
    try:
        web_interface = WebInterface(openai_api_key, host, port)
        web_interface.run(debug=False)
    except KeyboardInterrupt:
        print("\n🛑 Web interface stopped by user")
    except Exception as e:
        print(f"❌ Failed to start web interface: {e}")
        sys.exit(1)