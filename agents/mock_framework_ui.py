"""
Mock Framework UI Integration
Web interface for dependency analysis and mock management with real-time configuration
"""

import json
import asyncio
from typing import Dict, List, Any, Optional
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from flask import Flask, render_template_string, request, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room

# Import our system components
from dependency_analyzer import DependencyAnalyzer, DependencyType, MockType, MockConfiguration
from knowledge_store import KnowledgeStore


class MockFrameworkUI:
    """
    Web interface for dependency analysis and mock framework management
    Provides real-time visualization and configuration of dependencies and mocks
    """
    
    def __init__(self, knowledge_store: KnowledgeStore, openai_api_key: str):
        self.knowledge_store = knowledge_store
        self.openai_api_key = openai_api_key
        self.dependency_analyzer = DependencyAnalyzer(openai_api_key, knowledge_store)
        
        # Initialize Flask app
        self.app = Flask(__name__)
        self.app.config['SECRET_KEY'] = 'acceptance-testing-secret-key'
        self.socketio = SocketIO(self.app, cors_allowed_origins="*")
        
        # Analysis state
        self.current_analysis: Optional[Dict[str, Any]] = None
        self.active_projects: Dict[str, Dict[str, Any]] = {}
        self.mock_configurations: Dict[str, List[MockConfiguration]] = {}
        
        # Setup routes and event handlers
        self._setup_routes()
        self._setup_socket_events()
    
    def _setup_routes(self):
        """Setup Flask routes for the web interface"""
        
        @self.app.route('/')
        def index():
            """Main dashboard for dependency analysis and mock management"""
            return render_template_string(self._get_main_template())
        
        @self.app.route('/api/projects')
        def get_projects():
            """Get list of analyzed projects"""
            return jsonify(list(self.active_projects.keys()))
        
        @self.app.route('/api/project/<project_id>/analysis')
        def get_project_analysis(project_id: str):
            """Get dependency analysis for a specific project"""
            if project_id in self.active_projects:
                return jsonify(self.active_projects[project_id])
            return jsonify({'error': 'Project not found'}), 404
        
        @self.app.route('/api/project/<project_id>/mocks')
        def get_project_mocks(project_id: str):
            """Get mock configurations for a specific project"""
            if project_id in self.mock_configurations:
                mocks = [asdict(mock) for mock in self.mock_configurations[project_id]]
                return jsonify(mocks)
            return jsonify([])
        
        @self.app.route('/api/project/<project_id>/models')
        def get_project_models(project_id: str):
            """Get model/entity/bean/POJO analysis for a specific project"""
            if project_id in self.active_projects:
                analysis = self.active_projects[project_id]
                return jsonify({
                    'models_and_entities': analysis.get('models_and_entities', []),
                    'beans_and_pojos': analysis.get('beans_and_pojos', []),
                    'field_analysis': analysis.get('field_analysis', {}),
                    'relationship_mapping': analysis.get('relationship_mapping', [])
                })
            return jsonify({})
        
        @self.app.route('/api/project/<project_id>/model/<model_name>/mock')
        def get_model_mock_data(project_id: str, model_name: str):
            """Get mock data for a specific model"""
            try:
                # Get model analysis from knowledge store
                project_analysis = self.active_projects.get(project_id)
                if not project_analysis:
                    return jsonify({'error': 'Project not found'}), 404
                
                # Find the specific model
                all_models = project_analysis.get('models_and_entities', []) + project_analysis.get('beans_and_pojos', [])
                target_model = None
                
                for model in all_models:
                    if model['name'] == model_name or model['class_name'] == model_name:
                        target_model = model
                        break
                
                if not target_model:
                    return jsonify({'error': 'Model not found'}), 404
                
                # Generate sample mock data
                mock_data = self._generate_model_mock_data(target_model)
                return jsonify(mock_data)
                
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/mock/generate', methods=['POST'])
        def generate_mock():
            """Generate mock configuration for a specific dependency"""
            data = request.json
            dependency_name = data.get('dependency_name')
            mock_type = data.get('mock_type')
            project_id = data.get('project_id')
            
            if not all([dependency_name, mock_type, project_id]):
                return jsonify({'error': 'Missing required parameters'}), 400
            
            try:
                # Find dependency in project analysis
                project_analysis = self.active_projects.get(project_id)
                if not project_analysis:
                    return jsonify({'error': 'Project not found'}), 404
                
                dependency = None
                for dep_dict in project_analysis.get('dependencies', []):
                    if dep_dict['name'] == dependency_name:
                        dependency = dep_dict
                        break
                
                if not dependency:
                    return jsonify({'error': 'Dependency not found'}), 404
                
                # Generate mock configuration
                mock_config = self._generate_custom_mock(dependency, MockType(mock_type))
                
                # Store mock configuration
                if project_id not in self.mock_configurations:
                    self.mock_configurations[project_id] = []
                self.mock_configurations[project_id].append(mock_config)
                
                # Emit update to connected clients
                self.socketio.emit('mock_generated', {
                    'project_id': project_id,
                    'mock_config': asdict(mock_config)
                })
                
                return jsonify(asdict(mock_config))
                
            except Exception as e:
                return jsonify({'error': str(e)}), 500
    
    def _setup_socket_events(self):
        """Setup Socket.IO event handlers for real-time communication"""
        
        @self.socketio.on('connect')
        def handle_connect():
            """Handle client connection"""
            print(f"Client connected: {request.sid}")
            emit('connected', {'message': 'Connected to Mock Framework UI'})
        
        @self.socketio.on('disconnect')
        def handle_disconnect():
            """Handle client disconnection"""
            print(f"Client disconnected: {request.sid}")
        
        @self.socketio.on('join_project')
        def handle_join_project(data):
            """Join a project room for real-time updates"""
            project_id = data.get('project_id')
            if project_id:
                join_room(project_id)
                emit('joined_project', {'project_id': project_id})
        
        @self.socketio.on('leave_project')
        def handle_leave_project(data):
            """Leave a project room"""
            project_id = data.get('project_id')
            if project_id:
                leave_room(project_id)
                emit('left_project', {'project_id': project_id})
        
        @self.socketio.on('analyze_project')
        def handle_analyze_project(data):
            """Start dependency analysis for a project"""
            project_path = data.get('project_path')
            
            if not project_path or not Path(project_path).exists():
                emit('analysis_error', {'error': 'Invalid project path'})
                return
            
            try:
                # Start analysis in background
                self.socketio.start_background_task(self._analyze_project_async, project_path, request.sid)
                emit('analysis_started', {'project_path': project_path})
                
            except Exception as e:
                emit('analysis_error', {'error': str(e)})
        
        @self.socketio.on('generate_mock')
        def handle_generate_mock(data):
            """Generate mock for a specific dependency"""
            try:
                dependency_name = data.get('dependency_name')
                mock_type = data.get('mock_type')
                project_id = data.get('project_id')
                
                # Generate mock configuration
                mock_config = self._generate_realtime_mock(dependency_name, mock_type, project_id)
                
                if mock_config:
                    emit('mock_generated', {
                        'project_id': project_id,
                        'mock_config': asdict(mock_config)
                    })
                else:
                    emit('mock_error', {'error': 'Failed to generate mock'})
                    
            except Exception as e:
                emit('mock_error', {'error': str(e)})
        
        @self.socketio.on('update_mock_config')
        def handle_update_mock_config(data):
            """Update mock configuration"""
            try:
                project_id = data.get('project_id')
                mock_name = data.get('mock_name')
                updates = data.get('updates', {})
                
                # Update mock configuration
                updated = self._update_mock_configuration(project_id, mock_name, updates)
                
                if updated:
                    emit('mock_updated', {
                        'project_id': project_id,
                        'mock_name': mock_name,
                        'updates': updates
                    })
                else:
                    emit('mock_error', {'error': 'Failed to update mock'})
                    
            except Exception as e:
                emit('mock_error', {'error': str(e)})
        
        @self.socketio.on('export_mocks')
        def handle_export_mocks(data):
            """Export mock configurations as test files"""
            try:
                project_id = data.get('project_id')
                export_format = data.get('format', 'java')
                
                # Export mock configurations
                exported_files = self._export_mock_configurations(project_id, export_format)
                
                emit('mocks_exported', {
                    'project_id': project_id,
                    'files': exported_files
                })
                
            except Exception as e:
                emit('export_error', {'error': str(e)})
    
    def _analyze_project_async(self, project_path: str, client_id: str):
        """Analyze project dependencies asynchronously"""
        
        try:
            # Emit progress updates
            self.socketio.emit('analysis_progress', {
                'stage': 'initializing',
                'message': 'Starting dependency analysis...'
            }, room=client_id)
            
            # Perform analysis
            analysis_result = self.dependency_analyzer.analyze_project_dependencies(project_path)
            
            # Generate project ID
            project_id = Path(project_path).name
            
            # Store analysis result
            self.active_projects[project_id] = analysis_result
            
            # Initialize mock configurations
            if project_id not in self.mock_configurations:
                self.mock_configurations[project_id] = []
            
            # Emit progress updates for each stage
            stages = [
                ('context_analyzed', 'Application context analyzed'),
                ('dependencies_identified', 'Dependencies identified'),
                ('mocks_recommended', 'Mock recommendations generated'),
                ('analysis_complete', 'Analysis completed successfully')
            ]
            
            for stage, message in stages:
                self.socketio.sleep(0.5)  # Simulate processing time
                self.socketio.emit('analysis_progress', {
                    'stage': stage,
                    'message': message
                }, room=client_id)
            
            # Emit final result
            self.socketio.emit('analysis_complete', {
                'project_id': project_id,
                'analysis': analysis_result
            }, room=client_id)
            
        except Exception as e:
            self.socketio.emit('analysis_error', {
                'error': str(e)
            }, room=client_id)
    
    def _generate_custom_mock(self, dependency: Dict[str, Any], mock_type: MockType) -> MockConfiguration:
        """Generate custom mock configuration for a dependency"""
        
        from dependency_analyzer import DependencyInfo
        
        # Convert dict back to DependencyInfo
        dep_info = DependencyInfo(
            name=dependency['name'],
            type=DependencyType(dependency['type']),
            class_name=dependency['class_name'],
            package_name=dependency['package_name'],
            annotation=dependency.get('annotation'),
            injection_point=dependency['injection_point'],
            scope=dependency['scope'],
            configuration_required=dependency['configuration_required'],
            external_endpoints=dependency['external_endpoints'],
            data_sources=dependency['data_sources'],
            mock_recommendations=[]
        )
        
        # Generate mock configuration
        mock_config = self.dependency_analyzer._create_mock_configuration(dep_info, mock_type)
        return mock_config
    
    def _generate_realtime_mock(self, dependency_name: str, mock_type: str, project_id: str) -> Optional[MockConfiguration]:
        """Generate mock configuration in real-time"""
        
        try:
            project_analysis = self.active_projects.get(project_id)
            if not project_analysis:
                return None
            
            # Find dependency
            dependency = None
            for dep_dict in project_analysis.get('dependencies', []):
                if dep_dict['name'] == dependency_name:
                    dependency = dep_dict
                    break
            
            if not dependency:
                return None
            
            # Generate mock
            mock_config = self._generate_custom_mock(dependency, MockType(mock_type))
            
            # Store mock configuration
            if project_id not in self.mock_configurations:
                self.mock_configurations[project_id] = []
            self.mock_configurations[project_id].append(mock_config)
            
            return mock_config
            
        except Exception as e:
            print(f"Error generating real-time mock: {e}")
            return None
    
    def _update_mock_configuration(self, project_id: str, mock_name: str, updates: Dict[str, Any]) -> bool:
        """Update mock configuration with new values"""
        
        try:
            mocks = self.mock_configurations.get(project_id, [])
            
            for mock_config in mocks:
                if mock_config.dependency_name == mock_name:
                    # Update fields
                    for field, value in updates.items():
                        if hasattr(mock_config, field):
                            setattr(mock_config, field, value)
                    return True
            
            return False
            
        except Exception as e:
            print(f"Error updating mock configuration: {e}")
            return False
    
    def _export_mock_configurations(self, project_id: str, export_format: str) -> List[Dict[str, str]]:
        """Export mock configurations as test files"""
        
        exported_files = []
        
        try:
            mocks = self.mock_configurations.get(project_id, [])
            
            if export_format == 'java':
                # Group mocks by test class
                test_classes = {}
                
                for mock_config in mocks:
                    class_name = f"{mock_config.dependency_name.title()}MockTest"
                    
                    if class_name not in test_classes:
                        test_classes[class_name] = {
                            'class_name': class_name,
                            'imports': set(),
                            'annotations': set(),
                            'mocks': []
                        }
                    
                    test_classes[class_name]['mocks'].append(mock_config)
                    test_classes[class_name]['imports'].update(mock_config.imports_required)
                    test_classes[class_name]['annotations'].update(mock_config.annotations_required)
                
                # Generate Java test files
                for class_name, test_class in test_classes.items():
                    java_content = self._generate_java_test_class(test_class)
                    
                    exported_files.append({
                        'filename': f"{class_name}.java",
                        'content': java_content,
                        'type': 'java_test'
                    })
            
            elif export_format == 'configuration':
                # Export as configuration file
                config_content = self._generate_test_configuration(mocks)
                
                exported_files.append({
                    'filename': 'test-configuration.yml',
                    'content': config_content,
                    'type': 'configuration'
                })
            
        except Exception as e:
            print(f"Error exporting mock configurations: {e}")
        
        return exported_files
    
    def _generate_model_mock_data(self, model: Dict[str, Any]) -> Dict[str, Any]:
        """Generate comprehensive mock data for a model"""
        
        mock_data = {
            'model_info': {
                'name': model['name'],
                'class_name': model['class_name'],
                'package_name': model['package_name'],
                'model_type': model['model_type'],
                'annotations': model['annotations']
            },
            'field_mocks': {},
            'sample_instances': {},
            'factory_methods': {},
            'builder_code': '',
            'test_scenarios': []
        }
        
        # Generate field-specific mock data
        for field in model.get('fields', []):
            field_mock = self._generate_field_mock_data(field)
            mock_data['field_mocks'][field['name']] = field_mock
        
        # Generate sample instances
        mock_data['sample_instances'] = {
            'valid': self._generate_sample_instance(model, 'valid'),
            'invalid': self._generate_sample_instance(model, 'invalid'),
            'minimal': self._generate_sample_instance(model, 'minimal'),
            'complete': self._generate_sample_instance(model, 'complete')
        }
        
        # Generate factory methods
        mock_data['factory_methods'] = self._generate_factory_methods(model)
        
        # Generate builder code if applicable
        if model.get('mock_configuration', {}).get('builder_pattern'):
            mock_data['builder_code'] = self._generate_builder_code(model)
        
        # Generate test scenarios
        mock_data['test_scenarios'] = self._generate_model_test_scenarios(model)
        
        return mock_data
    
    def _generate_field_mock_data(self, field: Dict[str, Any]) -> Dict[str, Any]:
        """Generate mock data for a specific field"""
        
        field_mock = {
            'name': field['name'],
            'type': field['type'],
            'java_type': field['java_type'],
            'mock_strategy': field['mock_strategy'],
            'sample_values': {},
            'generators': []
        }
        
        # Generate sample values based on mock strategy
        strategy = field['mock_strategy']
        
        if strategy == 'email_generator':
            field_mock['sample_values'] = {
                'valid': ['john.doe@example.com', 'jane.smith@test.org', 'user123@domain.co.uk'],
                'invalid': ['invalid-email', '@missing-local.com', 'no-at-symbol.com']
            }
            field_mock['generators'] = ['RandomEmailGenerator', 'PatternEmailGenerator']
            
        elif strategy == 'random_string':
            field_mock['sample_values'] = {
                'valid': ['TestString123', 'SampleData', 'MockValue'],
                'invalid': ['', None, 'x' * 1000]  # Empty, null, too long
            }
            field_mock['generators'] = ['RandomStringGenerator', 'FixedStringGenerator']
            
        elif strategy == 'random_number':
            field_mock['sample_values'] = {
                'valid': [123, 456, 789],
                'invalid': [-1, 0, None] if 'required' in field.get('validation_rules', []) else []
            }
            field_mock['generators'] = ['RandomIntegerGenerator', 'SequentialNumberGenerator']
            
        elif strategy == 'date_generator':
            field_mock['sample_values'] = {
                'valid': ['2023-12-01', '2024-01-15', '2023-06-30'],
                'invalid': ['invalid-date', '2023-13-01', '2023-02-30']
            }
            field_mock['generators'] = ['RandomDateGenerator', 'FixedDateGenerator']
            
        elif strategy == 'uuid_generator':
            field_mock['sample_values'] = {
                'valid': ['550e8400-e29b-41d4-a716-446655440000', 'f47ac10b-58cc-4372-a567-0e02b2c3d479'],
                'invalid': ['not-a-uuid', '123-456-789']
            }
            field_mock['generators'] = ['UUIDGenerator']
            
        elif strategy == 'relationship_mock':
            field_mock['sample_values'] = {
                'valid': ['MockedRelationshipEntity', 'StubRelationshipObject'],
                'invalid': [None, 'InvalidRelationship']
            }
            field_mock['generators'] = ['RelationshipMockGenerator', 'EntityStubGenerator']
            
        else:
            field_mock['sample_values'] = {
                'valid': ['DefaultValue', 'TestValue'],
                'invalid': [None, 'Invalid']
            }
            field_mock['generators'] = ['DefaultGenerator']
        
        return field_mock
    
    def _generate_sample_instance(self, model: Dict[str, Any], variant: str) -> Dict[str, Any]:
        """Generate a sample instance of the model"""
        
        instance = {}
        
        for field in model.get('fields', []):
            field_name = field['name']
            field_type = field['type']
            mock_strategy = field['mock_strategy']
            
            if variant == 'valid':
                instance[field_name] = self._get_valid_field_value(field_type, mock_strategy)
            elif variant == 'invalid':
                instance[field_name] = self._get_invalid_field_value(field)
            elif variant == 'minimal':
                if 'required' in field.get('validation_rules', []):
                    instance[field_name] = self._get_valid_field_value(field_type, mock_strategy)
            elif variant == 'complete':
                instance[field_name] = self._get_valid_field_value(field_type, mock_strategy)
        
        return instance
    
    def _get_valid_field_value(self, field_type: str, mock_strategy: str) -> Any:
        """Get a valid sample value for a field"""
        
        if mock_strategy == 'email_generator':
            return 'test@example.com'
        elif mock_strategy == 'random_string':
            return 'TestValue'
        elif mock_strategy == 'random_number':
            return 42
        elif mock_strategy == 'date_generator':
            return '2023-12-01T10:00:00'
        elif mock_strategy == 'uuid_generator':
            return '550e8400-e29b-41d4-a716-446655440000'
        elif mock_strategy == 'random_boolean':
            return True
        elif mock_strategy == 'decimal_generator':
            return 123.45
        elif mock_strategy == 'relationship_mock':
            return {'id': 1, 'name': 'RelatedEntity'}
        else:
            if field_type == 'String':
                return 'DefaultString'
            elif field_type in ['Integer', 'Long']:
                return 100
            elif field_type == 'Boolean':
                return True
            else:
                return 'DefaultValue'
    
    def _get_invalid_field_value(self, field: Dict[str, Any]) -> Any:
        """Get an invalid sample value for a field (for negative testing)"""
        
        validation_rules = field.get('validation_rules', [])
        
        if 'required' in validation_rules:
            return None
        elif 'email_format' in validation_rules:
            return 'invalid-email'
        elif field['type'] == 'String':
            return ''
        elif field['type'] in ['Integer', 'Long']:
            return -1
        else:
            return None
    
    def _generate_factory_methods(self, model: Dict[str, Any]) -> Dict[str, str]:
        """Generate factory method code for the model"""
        
        class_name = model['class_name']
        
        return {
            'valid_factory': f'''
public static {class_name} create{class_name}Valid() {{
    return {class_name}.builder()
{self._generate_builder_calls(model, 'valid')}
        .build();
}}''',
            'invalid_factory': f'''
public static {class_name} create{class_name}Invalid() {{
    return {class_name}.builder()
{self._generate_builder_calls(model, 'invalid')}
        .build();
}}''',
            'list_factory': f'''
public static List<{class_name}> create{class_name}List(int count) {{
    return IntStream.range(0, count)
        .mapToObj(i -> create{class_name}Valid())
        .collect(Collectors.toList());
}}'''
        }
    
    def _generate_builder_calls(self, model: Dict[str, Any], variant: str) -> str:
        """Generate builder method calls"""
        
        calls = []
        for field in model.get('fields', []):
            if field.get('relationship_type'):
                continue  # Skip relationships in basic builders
            
            field_name = field['name']
            value = self._get_valid_field_value(field['type'], field['mock_strategy'])
            
            if variant == 'invalid':
                value = self._get_invalid_field_value(field)
            
            if isinstance(value, str) and value != 'None':
                calls.append(f'        .{field_name}("{value}")')
            else:
                calls.append(f'        .{field_name}({value})')
        
        return '\n'.join(calls)
    
    def _generate_builder_code(self, model: Dict[str, Any]) -> str:
        """Generate test builder pattern code"""
        
        class_name = model['class_name']
        
        return f'''
public class {class_name}TestBuilder {{
    
    private {class_name}.{class_name}Builder builder;
    
    public static {class_name}TestBuilder a{class_name}() {{
        return new {class_name}TestBuilder();
    }}
    
    public {class_name}TestBuilder() {{
        builder = {class_name}.builder();
        // Set defaults
{self._generate_default_values(model)}
    }}
    
{self._generate_with_methods(model)}
    
    public {class_name} build() {{
        return builder.build();
    }}
}}'''
    
    def _generate_default_values(self, model: Dict[str, Any]) -> str:
        """Generate default values for builder"""
        
        defaults = []
        for field in model.get('fields', []):
            if 'required' in field.get('validation_rules', []):
                value = self._get_valid_field_value(field['type'], field['mock_strategy'])
                if isinstance(value, str):
                    defaults.append(f'        builder.{field["name"]}("{value}");')
                else:
                    defaults.append(f'        builder.{field["name"]}({value});')
        
        return '\n'.join(defaults)
    
    def _generate_with_methods(self, model: Dict[str, Any]) -> str:
        """Generate fluent 'with' methods for builder"""
        
        methods = []
        for field in model.get('fields', []):
            if not field.get('relationship_type'):
                method = f'''    public {model["class_name"]}TestBuilder with{field["name"].title()}({field["java_type"]} {field["name"]}) {{
        builder.{field["name"]}({field["name"]});
        return this;
    }}'''
                methods.append(method)
        
        return '\n\n'.join(methods)
    
    def _generate_model_test_scenarios(self, model: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate test scenarios for the model"""
        
        scenarios = []
        
        # Basic validation scenario
        scenarios.append({
            'name': 'Valid Model Creation',
            'type': 'positive',
            'description': f'Test successful creation of {model["class_name"]} with valid data',
            'test_code': f'''
@Test
void test{model["class_name"]}Creation() {{
    {model["class_name"]} {model["name"]} = {model["class_name"]}Factory.create{model["class_name"]}Valid();
    
    assertNotNull({model["name"]});
    // Add specific field assertions
}}'''
        })
        
        # Validation failure scenario
        scenarios.append({
            'name': 'Invalid Model Validation',
            'type': 'negative',
            'description': f'Test validation failures for {model["class_name"]} with invalid data',
            'test_code': f'''
@Test
void test{model["class_name"]}ValidationFailure() {{
    {model["class_name"]} invalid{model["class_name"]} = {model["class_name"]}Factory.create{model["class_name"]}Invalid();
    
    Set<ConstraintViolation<{model["class_name"]}>> violations = validator.validate(invalid{model["class_name"]});
    assertFalse(violations.isEmpty());
}}'''
        })
        
        # Serialization scenario if applicable
        if model.get('serialization_info', {}).get('json_annotations'):
            scenarios.append({
                'name': 'JSON Serialization',
                'type': 'functional',
                'description': f'Test JSON serialization/deserialization of {model["class_name"]}',
                'test_code': f'''
@Test
void test{model["class_name"]}JsonSerialization() throws Exception {{
    {model["class_name"]} original = {model["class_name"]}Factory.create{model["class_name"]}Valid();
    
    String json = objectMapper.writeValueAsString(original);
    {model["class_name"]} deserialized = objectMapper.readValue(json, {model["class_name"]}.class);
    
    assertEquals(original, deserialized);
}}'''
            })
        
        return scenarios
    
    def _generate_java_test_class(self, test_class: Dict[str, Any]) -> str:
        """Generate Java test class content"""
        
        imports = '\n'.join(f"import {imp};" for imp in sorted(test_class['imports']))
        annotations = '\n'.join(test_class['annotations'])
        
        mock_setups = []
        test_methods = []
        
        for mock_config in test_class['mocks']:
            # Add mock setup
            mock_setups.append(f"    {mock_config.setup_code}")
            
            # Generate test method
            test_method = f"""
    @Test
    void test{mock_config.dependency_name.title()}Mock() {{
        // Test data setup
        {mock_config.test_data}
        
        // Test execution and verification
        {mock_config.verification_code}
    }}
"""
            test_methods.append(test_method)
        
        java_content = f"""
{imports}

{annotations}
class {test_class['class_name']} {{

    // Mock setups
{chr(10).join(mock_setups)}

    @BeforeEach
    void setUp() {{
        // Initialize mocks and test data
    }}
{chr(10).join(test_methods)}
}}
"""
        
        return java_content
    
    def _generate_test_configuration(self, mocks: List[MockConfiguration]) -> str:
        """Generate test configuration YAML"""
        
        config = {
            'test_configuration': {
                'mocks': []
            }
        }
        
        for mock_config in mocks:
            mock_dict = {
                'name': mock_config.dependency_name,
                'type': mock_config.mock_type.value,
                'class': mock_config.mock_class_name,
                'imports': mock_config.imports_required,
                'annotations': mock_config.annotations_required
            }
            config['test_configuration']['mocks'].append(mock_dict)
        
        import yaml
        return yaml.dump(config, default_flow_style=False)
    
    def _get_main_template(self) -> str:
        """Get the main HTML template for the web interface"""
        
        return """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Mock Framework UI - Dependency Analysis & Mock Management</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.1/socket.io.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }
        
        .header {
            background: rgba(255, 255, 255, 0.95);
            border-radius: 15px;
            padding: 30px;
            margin-bottom: 30px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.2);
        }
        
        .header h1 {
            color: #2c3e50;
            font-size: 2.5em;
            font-weight: 700;
            text-align: center;
            margin-bottom: 10px;
        }
        
        .header p {
            color: #7f8c8d;
            text-align: center;
            font-size: 1.2em;
        }
        
        .dashboard {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 30px;
            margin-bottom: 30px;
        }
        
        .card {
            background: rgba(255, 255, 255, 0.95);
            border-radius: 15px;
            padding: 25px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.2);
        }
        
        .card h3 {
            color: #2c3e50;
            margin-bottom: 20px;
            font-size: 1.4em;
            font-weight: 600;
        }
        
        .project-analyzer {
            grid-column: span 2;
        }
        
        .form-group {
            margin-bottom: 20px;
        }
        
        .form-group label {
            display: block;
            margin-bottom: 8px;
            font-weight: 600;
            color: #34495e;
        }
        
        .form-group input, .form-group select {
            width: 100%;
            padding: 12px;
            border: 2px solid #e0e6ed;
            border-radius: 8px;
            font-size: 14px;
            transition: border-color 0.3s;
        }
        
        .form-group input:focus, .form-group select:focus {
            outline: none;
            border-color: #667eea;
        }
        
        .btn {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 12px 24px;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
            transition: transform 0.2s, box-shadow 0.2s;
        }
        
        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4);
        }
        
        .btn:disabled {
            opacity: 0.6;
            cursor: not-allowed;
            transform: none;
        }
        
        .progress-bar {
            width: 100%;
            height: 8px;
            background: #e0e6ed;
            border-radius: 4px;
            margin: 20px 0;
            overflow: hidden;
        }
        
        .progress-fill {
            height: 100%;
            background: linear-gradient(90deg, #667eea, #764ba2);
            width: 0%;
            transition: width 0.5s;
        }
        
        .status {
            padding: 10px;
            border-radius: 8px;
            margin: 10px 0;
            font-weight: 600;
        }
        
        .status.success {
            background: #d4edda;
            color: #155724;
            border: 1px solid #c3e6cb;
        }
        
        .status.error {
            background: #f8d7da;
            color: #721c24;
            border: 1px solid #f5c6cb;
        }
        
        .status.info {
            background: #d1ecf1;
            color: #0c5460;
            border: 1px solid #bee5eb;
        }
        
        .dependency-list {
            max-height: 400px;
            overflow-y: auto;
            border: 1px solid #e0e6ed;
            border-radius: 8px;
            padding: 15px;
        }
        
        .dependency-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 12px;
            border-bottom: 1px solid #e0e6ed;
            transition: background-color 0.2s;
        }
        
        .dependency-item:hover {
            background: #f8f9fa;
        }
        
        .dependency-item:last-child {
            border-bottom: none;
        }
        
        .dependency-info {
            flex-grow: 1;
        }
        
        .dependency-name {
            font-weight: 600;
            color: #2c3e50;
        }
        
        .dependency-type {
            color: #7f8c8d;
            font-size: 0.9em;
        }
        
        .mock-actions {
            display: flex;
            gap: 10px;
        }
        
        .mock-btn {
            padding: 6px 12px;
            font-size: 12px;
            border-radius: 4px;
            border: none;
            cursor: pointer;
            transition: background-color 0.2s;
        }
        
        .mock-btn.mockito {
            background: #28a745;
            color: white;
        }
        
        .mock-btn.wiremock {
            background: #17a2b8;
            color: white;
        }
        
        .mock-btn.testcontainers {
            background: #ffc107;
            color: #212529;
        }
        
        .mock-configurations {
            max-height: 500px;
            overflow-y: auto;
        }
        
        .mock-config {
            border: 1px solid #e0e6ed;
            border-radius: 8px;
            margin-bottom: 15px;
            padding: 15px;
            background: #f8f9fa;
        }
        
        .mock-config h4 {
            color: #2c3e50;
            margin-bottom: 10px;
        }
        
        .mock-code {
            background: #263238;
            color: #ffffff;
            padding: 15px;
            border-radius: 8px;
            font-family: 'Courier New', monospace;
            font-size: 12px;
            white-space: pre-wrap;
            overflow-x: auto;
            margin: 10px 0;
        }
        
        .connection-status {
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 10px 15px;
            border-radius: 8px;
            font-weight: 600;
            z-index: 1000;
        }
        
        .connection-status.connected {
            background: #d4edda;
            color: #155724;
            border: 1px solid #c3e6cb;
        }
        
        .connection-status.disconnected {
            background: #f8d7da;
            color: #721c24;
            border: 1px solid #f5c6cb;
        }
        
        .charts-section {
            grid-column: span 2;
            margin-top: 30px;
        }
        
        .charts-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 30px;
        }
        
        .model-tabs {
            display: flex;
            margin-bottom: 20px;
            border-bottom: 2px solid #e0e6ed;
        }
        
        .tab-btn {
            background: none;
            border: none;
            padding: 12px 20px;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
            color: #7f8c8d;
            border-bottom: 3px solid transparent;
            transition: all 0.3s;
        }
        
        .tab-btn.active {
            color: #2c3e50;
            border-bottom-color: #667eea;
        }
        
        .tab-btn:hover {
            color: #2c3e50;
            background: #f8f9fa;
        }
        
        .tab-content {
            display: none;
        }
        
        .tab-content.active {
            display: block;
        }
        
        .model-list {
            max-height: 400px;
            overflow-y: auto;
        }
        
        .model-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 15px;
            border: 1px solid #e0e6ed;
            border-radius: 8px;
            margin-bottom: 10px;
            background: #f8f9fa;
            transition: all 0.2s;
        }
        
        .model-item:hover {
            background: #e9ecef;
            border-color: #667eea;
            transform: translateY(-1px);
            box-shadow: 0 2px 8px rgba(102, 126, 234, 0.1);
        }
        
        .model-info {
            flex-grow: 1;
        }
        
        .model-name {
            font-weight: 600;
            color: #2c3e50;
            font-size: 1.1em;
        }
        
        .model-type {
            color: #7f8c8d;
            font-size: 0.9em;
            margin-top: 2px;
        }
        
        .model-details {
            color: #6c757d;
            font-size: 0.85em;
            margin-top: 4px;
        }
        
        .model-actions {
            display: flex;
            gap: 8px;
        }
        
        .model-btn {
            padding: 6px 12px;
            font-size: 12px;
            border-radius: 4px;
            border: none;
            cursor: pointer;
            transition: all 0.2s;
            font-weight: 600;
        }
        
        .model-btn.view {
            background: #17a2b8;
            color: white;
        }
        
        .model-btn.mock {
            background: #28a745;
            color: white;
        }
        
        .model-btn.factory {
            background: #ffc107;
            color: #212529;
        }
        
        .model-btn:hover {
            transform: translateY(-1px);
            box-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
        }
        
        .field-analysis {
            max-height: 400px;
            overflow-y: auto;
        }
        
        .field-item {
            padding: 10px;
            border-bottom: 1px solid #e0e6ed;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .field-item:last-child {
            border-bottom: none;
        }
        
        .field-name {
            font-weight: 600;
            color: #2c3e50;
        }
        
        .field-type {
            color: #6f42c1;
            font-family: monospace;
            font-size: 0.9em;
        }
        
        .field-strategy {
            background: #e7f3ff;
            color: #0056b3;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 0.8em;
            font-weight: 600;
        }
        
        .model-detail-card {
            grid-column: span 2;
            margin-top: 30px;
        }
        
        .model-detail-content {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
        }
        
        .detail-section {
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
            border: 1px solid #e0e6ed;
        }
        
        .detail-section h4 {
            color: #2c3e50;
            margin-bottom: 10px;
            font-size: 1.1em;
        }
        
        .annotation-tag {
            background: #6f42c1;
            color: white;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 0.8em;
            margin: 2px;
            display: inline-block;
        }
        
        .relationship-item {
            background: #fff3cd;
            border: 1px solid #ffeaa7;
            padding: 8px;
            border-radius: 4px;
            margin: 4px 0;
        }
        
        .relationship-type {
            font-weight: 600;
            color: #856404;
        }
        
        /* Modal styles */
        .modal {
            display: block;
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            overflow: auto;
            background-color: rgba(0, 0, 0, 0.5);
            animation: fadeIn 0.3s;
        }
        
        .modal-content {
            background-color: #fefefe;
            margin: 5% auto;
            padding: 20px;
            border: none;
            border-radius: 10px;
            width: 90%;
            max-width: 800px;
            max-height: 80vh;
            overflow-y: auto;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.3);
            animation: slideIn 0.3s;
        }
        
        .close {
            color: #aaa;
            float: right;
            font-size: 28px;
            font-weight: bold;
            cursor: pointer;
            margin-top: -10px;
        }
        
        .close:hover,
        .close:focus {
            color: #000;
        }
        
        @keyframes fadeIn {
            from { opacity: 0; }
            to { opacity: 1; }
        }
        
        @keyframes slideIn {
            from { transform: translateY(-50px); opacity: 0; }
            to { transform: translateY(0); opacity: 1; }
        }
        
        .modal pre {
            background: #f8f9fa;
            border: 1px solid #e9ecef;
            border-radius: 4px;
            padding: 15px;
            overflow-x: auto;
            font-family: 'Courier New', monospace;
            font-size: 14px;
            line-height: 1.4;
            max-height: 400px;
        }
        
        .modal button {
            background: #28a745;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            cursor: pointer;
            margin-top: 10px;
            font-weight: 600;
        }
        
        .modal button:hover {
            background: #218838;
        }
        
        .chart-container {
            height: 300px;
        }
        
        @media (max-width: 768px) {
            .dashboard {
                grid-template-columns: 1fr;
            }
            
            .charts-grid {
                grid-template-columns: 1fr;
            }
            
            .project-analyzer {
                grid-column: span 1;
            }
            
            .charts-section {
                grid-column: span 1;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎭 Mock Framework UI</h1>
            <p>Comprehensive Dependency Analysis & Mock Management for Acceptance Testing</p>
        </div>
        
        <div class="connection-status" id="connectionStatus">
            🔌 Connecting...
        </div>
        
        <div class="dashboard">
            <div class="card project-analyzer">
                <h3>🔍 Project Dependency Analyzer</h3>
                
                <div class="form-group">
                    <label for="projectPath">Project Path:</label>
                    <input type="text" id="projectPath" placeholder="/path/to/spring-boot-project" />
                </div>
                
                <button class="btn" id="analyzeBtn" onclick="analyzeProject()">
                    🚀 Analyze Dependencies
                </button>
                
                <div class="progress-bar" style="display: none;" id="progressBar">
                    <div class="progress-fill" id="progressFill"></div>
                </div>
                
                <div id="analysisStatus"></div>
            </div>
            
            <div class="card">
                <h3>📊 Analysis Summary</h3>
                <div id="analysisSummary">
                    <p>No analysis performed yet. Enter a project path and click "Analyze Dependencies" to start.</p>
                </div>
            </div>
            
            <div class="card">
                <h3>🌸 Spring Components & Dependencies</h3>
                <div class="dependency-list" id="dependencyList">
                    <p>Dependencies will appear here after analysis...</p>
                </div>
            </div>
            
            <div class="card">
                <h3>📋 Models, Entities, Beans & POJOs</h3>
                <div class="model-tabs">
                    <button class="tab-btn active" onclick="showModelTab('entities')">�️ Entities</button>
                    <button class="tab-btn" onclick="showModelTab('beans')">🫘 Beans & POJOs</button>
                    <button class="tab-btn" onclick="showModelTab('fields')">🔍 Field Analysis</button>
                </div>
                <div class="model-content">
                    <div id="entitiesTab" class="tab-content active">
                        <div class="model-list" id="entitiesList">
                            <p>Entities will appear here after analysis...</p>
                        </div>
                    </div>
                    <div id="beansTab" class="tab-content">
                        <div class="model-list" id="beansList">
                            <p>Beans and POJOs will appear here after analysis...</p>
                        </div>
                    </div>
                    <div id="fieldsTab" class="tab-content">
                        <div class="field-analysis" id="fieldAnalysis">
                            <p>Field analysis will appear here after analysis...</p>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <div class="dashboard">
            <div class="card">
                <h3>🌸 Spring Components & Dependencies</h3>
                <div class="dependency-list" id="dependencyList">
                    <p>Dependencies will appear here after analysis...</p>
                </div>
            </div>
            
            <div class="card">
                <h3>�🎭 Mock Configurations</h3>
                <div class="mock-configurations" id="mockConfigurations">
                    <p>Mock configurations will appear here after generating mocks...</p>
                </div>
                
                <button class="btn" id="exportBtn" onclick="exportMocks()" style="margin-top: 15px;" disabled>
                    📄 Export Mock Configurations
                </button>
            </div>
        </div>
        
        <div class="dashboard">
            <div class="card model-detail-card" style="display: none;" id="modelDetailCard">
                <h3 id="modelDetailTitle">📋 Model Details</h3>
                <div class="model-detail-content" id="modelDetailContent">
                    <!-- Model details will be populated here -->
                </div>
            </div>
        </div>
        
        <div class="card charts-section">
            <h3>📈 Dependency Analysis Charts</h3>
            <div class="charts-grid">
                <div class="chart-container">
                    <canvas id="dependencyTypesChart"></canvas>
                </div>
                <div class="chart-container">
                    <canvas id="mockTypesChart"></canvas>
                </div>
            </div>
        </div>
    </div>

    <script>
        // Socket.IO connection
        const socket = io();
        let currentProjectId = null;
        let analysisData = null;
        let dependencyTypesChart = null;
        let mockTypesChart = null;
        
        // Connection status
        socket.on('connect', function() {
            updateConnectionStatus(true);
        });
        
        socket.on('disconnect', function() {
            updateConnectionStatus(false);
        });
        
        function updateConnectionStatus(connected) {
            const status = document.getElementById('connectionStatus');
            if (connected) {
                status.textContent = '🟢 Connected';
                status.className = 'connection-status connected';
            } else {
                status.textContent = '🔴 Disconnected';
                status.className = 'connection-status disconnected';
            }
        }
        
        // Analysis event handlers
        socket.on('analysis_started', function(data) {
            showStatus('🔄 Analysis started for: ' + data.project_path, 'info');
            document.getElementById('analyzeBtn').disabled = true;
            document.getElementById('progressBar').style.display = 'block';
        });
        
        socket.on('analysis_progress', function(data) {
            showStatus(data.message, 'info');
            updateProgress(getProgressPercentage(data.stage));
        });
        
        socket.on('analysis_complete', function(data) {
            currentProjectId = data.project_id;
            analysisData = data.analysis;
            
            showStatus('✅ Analysis completed successfully!', 'success');
            document.getElementById('analyzeBtn').disabled = false;
            document.getElementById('progressBar').style.display = 'none';
            document.getElementById('exportBtn').disabled = false;
            
            updateAnalysisSummary(data.analysis);
            updateDependencyList(data.analysis.dependencies);
            updateMockConfigurations(data.analysis.mock_configurations);
            updateCharts(data.analysis);
            
            socket.emit('join_project', {project_id: currentProjectId});
        });
        
        socket.on('analysis_error', function(data) {
            showStatus('❌ Analysis failed: ' + data.error, 'error');
            document.getElementById('analyzeBtn').disabled = false;
            document.getElementById('progressBar').style.display = 'none';
        });
        
        socket.on('mock_generated', function(data) {
            showStatus('🎭 Mock generated for: ' + data.mock_config.dependency_name, 'success');
            addMockConfiguration(data.mock_config);
        });
        
        socket.on('mocks_exported', function(data) {
            showStatus('📄 Mock configurations exported successfully!', 'success');
            downloadExportedFiles(data.files);
        });
        
        // UI Functions
        function analyzeProject() {
            const projectPath = document.getElementById('projectPath').value.trim();
            if (!projectPath) {
                showStatus('❌ Please enter a valid project path', 'error');
                return;
            }
            
            socket.emit('analyze_project', {project_path: projectPath});
        }
        
        function generateMock(dependencyName, mockType) {
            if (!currentProjectId) {
                showStatus('❌ No project analyzed yet', 'error');
                return;
            }
            
            socket.emit('generate_mock', {
                dependency_name: dependencyName,
                mock_type: mockType,
                project_id: currentProjectId
            });
        }
        
        function exportMocks() {
            if (!currentProjectId) {
                showStatus('❌ No project analyzed yet', 'error');
                return;
            }
            
            socket.emit('export_mocks', {
                project_id: currentProjectId,
                format: 'java'
            });
        }
        
        function showStatus(message, type) {
            const statusDiv = document.getElementById('analysisStatus');
            statusDiv.innerHTML = `<div class="status ${type}">${message}</div>`;
            
            // Auto-hide after 5 seconds for non-error messages
            if (type !== 'error') {
                setTimeout(() => {
                    statusDiv.innerHTML = '';
                }, 5000);
            }
        }
        
        function updateProgress(percentage) {
            document.getElementById('progressFill').style.width = percentage + '%';
        }
        
        function getProgressPercentage(stage) {
            const stages = {
                'initializing': 10,
                'context_analyzed': 25,
                'dependencies_identified': 50,
                'mocks_recommended': 75,
                'analysis_complete': 100
            };
            return stages[stage] || 0;
        }
        
        function updateAnalysisSummary(analysis) {
            const summary = document.getElementById('analysisSummary');
            const appContext = analysis.application_context;
            
            summary.innerHTML = `
                <h4>📊 Analysis Results</h4>
                <p><strong>Project:</strong> ${appContext.main_class || 'Unknown'}</p>
                <p><strong>Base Package:</strong> ${appContext.package_base || 'Unknown'}</p>
                <p><strong>Dependencies Found:</strong> ${analysis.dependencies.length}</p>
                <p><strong>Spring Components:</strong> ${analysis.spring_components.length}</p>
                <p><strong>External Integrations:</strong> ${analysis.external_integrations.length}</p>
                <p><strong>Database Dependencies:</strong> ${analysis.database_dependencies.length}</p>
                <p><strong>Mock Configurations:</strong> ${analysis.mock_configurations.length}</p>
            `;
        }
        
        function updateDependencyList(dependencies) {
            const listDiv = document.getElementById('dependencyList');
            
            if (dependencies.length === 0) {
                listDiv.innerHTML = '<p>No dependencies found.</p>';
                return;
            }
            
            let html = '';
            dependencies.forEach(dep => {
                html += `
                    <div class="dependency-item">
                        <div class="dependency-info">
                            <div class="dependency-name">${dep.name}</div>
                            <div class="dependency-type">${dep.type} - ${dep.class_name}</div>
                        </div>
                        <div class="mock-actions">
                            <button class="mock-btn mockito" onclick="generateMock('${dep.name}', 'mockito_mock')">
                                Mockito
                            </button>
                            <button class="mock-btn wiremock" onclick="generateMock('${dep.name}', 'wiremock_server')">
                                WireMock
                            </button>
                            <button class="mock-btn testcontainers" onclick="generateMock('${dep.name}', 'testcontainers')">
                                TestContainers
                            </button>
                        </div>
                    </div>
                `;
            });
            
            listDiv.innerHTML = html;
        }
        
        function updateMockConfigurations(mockConfigs) {
            const configsDiv = document.getElementById('mockConfigurations');
            
            if (mockConfigs.length === 0) {
                configsDiv.innerHTML = '<p>No mock configurations generated yet.</p>';
                return;
            }
            
            let html = '';
            mockConfigs.forEach(mock => {
                html += `
                    <div class="mock-config">
                        <h4>🎭 ${mock.mock_class_name}</h4>
                        <p><strong>Dependency:</strong> ${mock.dependency_name}</p>
                        <p><strong>Type:</strong> ${mock.mock_type}</p>
                        <div class="mock-code">${mock.setup_code}</div>
                        <div class="mock-code">${mock.test_data}</div>
                    </div>
                `;
            });
            
            configsDiv.innerHTML = html;
        }
        
        function addMockConfiguration(mockConfig) {
            const configsDiv = document.getElementById('mockConfigurations');
            
            // If first mock, clear placeholder text
            if (configsDiv.innerHTML.includes('Mock configurations will appear')) {
                configsDiv.innerHTML = '';
            }
            
            const mockHtml = `
                <div class="mock-config">
                    <h4>🎭 ${mockConfig.mock_class_name}</h4>
                    <p><strong>Dependency:</strong> ${mockConfig.dependency_name}</p>
                    <p><strong>Type:</strong> ${mockConfig.mock_type}</p>
                    <div class="mock-code">${mockConfig.setup_code}</div>
                    <div class="mock-code">${mockConfig.test_data}</div>
                </div>
            `;
            
            configsDiv.insertAdjacentHTML('beforeend', mockHtml);
        }
        
        function updateCharts(analysis) {
            updateDependencyTypesChart(analysis.dependencies);
            updateMockTypesChart(analysis.mock_configurations);
        }
        
        function updateDependencyTypesChart(dependencies) {
            const ctx = document.getElementById('dependencyTypesChart').getContext('2d');
            
            // Count dependency types
            const typeCounts = {};
            dependencies.forEach(dep => {
                typeCounts[dep.type] = (typeCounts[dep.type] || 0) + 1;
            });
            
            if (dependencyTypesChart) {
                dependencyTypesChart.destroy();
            }
            
            dependencyTypesChart = new Chart(ctx, {
                type: 'doughnut',
                data: {
                    labels: Object.keys(typeCounts),
                    datasets: [{
                        data: Object.values(typeCounts),
                        backgroundColor: [
                            '#FF6384',
                            '#36A2EB',
                            '#FFCE56',
                            '#4BC0C0',
                            '#9966FF',
                            '#FF9F40'
                        ]
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        title: {
                            display: true,
                            text: 'Dependency Types Distribution'
                        },
                        legend: {
                            position: 'bottom'
                        }
                    }
                }
            });
        }
        
        function updateMockTypesChart(mockConfigs) {
            const ctx = document.getElementById('mockTypesChart').getContext('2d');
            
            // Count mock types
            const typeCounts = {};
            mockConfigs.forEach(mock => {
                typeCounts[mock.mock_type] = (typeCounts[mock.mock_type] || 0) + 1;
            });
            
            if (mockTypesChart) {
                mockTypesChart.destroy();
            }
            
            mockTypesChart = new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: Object.keys(typeCounts),
                    datasets: [{
                        label: 'Mock Configurations',
                        data: Object.values(typeCounts),
                        backgroundColor: '#667eea'
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        title: {
                            display: true,
                            text: 'Mock Types Distribution'
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true
                        }
                    }
                }
            });
        }
        
        function downloadExportedFiles(files) {
            files.forEach(file => {
                const blob = new Blob([file.content], { type: 'text/plain' });
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = file.filename;
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                window.URL.revokeObjectURL(url);
            });
        }
        
        // Model tab functionality
        function switchTab(tabName) {
            // Hide all tab contents
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
            });
            
            // Remove active class from all buttons
            document.querySelectorAll('.tab-btn').forEach(btn => {
                btn.classList.remove('active');
            });
            
            // Show selected tab content
            document.getElementById(tabName).classList.add('active');
            
            // Add active class to selected button
            document.querySelector(`[onclick="switchTab('${tabName}')"]`).classList.add('active');
            
            // Load tab-specific data
            loadTabData(tabName);
        }
        
        function loadTabData(tabName) {
            if (tabName === 'entities') {
                loadEntities();
            } else if (tabName === 'beans-pojos') {
                loadBeansPojos();
            } else if (tabName === 'field-analysis') {
                loadFieldAnalysis();
            }
        }
        
        function loadEntities() {
            fetch('/api/models/entities')
                .then(response => response.json())
                .then(data => {
                    const container = document.getElementById('entities-list');
                    container.innerHTML = '';
                    
                    data.entities.forEach(entity => {
                        const item = createModelItem(entity, 'entity');
                        container.appendChild(item);
                    });
                })
                .catch(error => console.error('Error loading entities:', error));
        }
        
        function loadBeansPojos() {
            fetch('/api/models/beans-pojos')
                .then(response => response.json())
                .then(data => {
                    const container = document.getElementById('beans-pojos-list');
                    container.innerHTML = '';
                    
                    data.models.forEach(model => {
                        const item = createModelItem(model, 'bean-pojo');
                        container.appendChild(item);
                    });
                })
                .catch(error => console.error('Error loading beans/POJOs:', error));
        }
        
        function loadFieldAnalysis() {
            fetch('/api/models/field-analysis')
                .then(response => response.json())
                .then(data => {
                    const container = document.getElementById('field-analysis-list');
                    container.innerHTML = '';
                    
                    data.fields.forEach(field => {
                        const item = createFieldItem(field);
                        container.appendChild(item);
                    });
                })
                .catch(error => console.error('Error loading field analysis:', error));
        }
        
        function createModelItem(model, type) {
            const item = document.createElement('div');
            item.className = 'model-item';
            
            const fieldCount = model.fields ? model.fields.length : 0;
            const annotationCount = model.annotations ? model.annotations.length : 0;
            
            item.innerHTML = `
                <div class="model-info">
                    <div class="model-name">${model.name}</div>
                    <div class="model-type">${model.type || type}</div>
                    <div class="model-details">
                        Fields: ${fieldCount} | Annotations: ${annotationCount}
                        ${model.package ? `| Package: ${model.package}` : ''}
                    </div>
                </div>
                <div class="model-actions">
                    <button class="model-btn view" onclick="viewModelDetails('${model.name}', '${type}')">
                        View Details
                    </button>
                    <button class="model-btn mock" onclick="generateMock('${model.name}', '${type}')">
                        Generate Mock
                    </button>
                    <button class="model-btn factory" onclick="createTestFactory('${model.name}', '${type}')">
                        Test Factory
                    </button>
                </div>
            `;
            
            return item;
        }
        
        function createFieldItem(field) {
            const item = document.createElement('div');
            item.className = 'field-item';
            
            item.innerHTML = `
                <div>
                    <div class="field-name">${field.name}</div>
                    <div class="field-type">${field.type}</div>
                </div>
                <div class="field-strategy">${field.mock_strategy}</div>
            `;
            
            return item;
        }
        
        function viewModelDetails(modelName, type) {
            fetch(`/api/models/${type}/${modelName}/details`)
                .then(response => response.json())
                .then(data => {
                    showModelDetailModal(data);
                })
                .catch(error => console.error('Error loading model details:', error));
        }
        
        function generateMock(modelName, type) {
            fetch(`/api/models/${type}/${modelName}/mock`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            })
            .then(response => response.json())
            .then(data => {
                showMockCode(data.mock_code, modelName);
            })
            .catch(error => console.error('Error generating mock:', error));
        }
        
        function createTestFactory(modelName, type) {
            fetch(`/api/models/${type}/${modelName}/factory`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            })
            .then(response => response.json())
            .then(data => {
                showFactoryCode(data.factory_code, modelName);
            })
            .catch(error => console.error('Error creating test factory:', error));
        }
        
        function showModelDetailModal(modelData) {
            // Create and show modal with detailed model information
            const modal = document.createElement('div');
            modal.className = 'modal';
            modal.innerHTML = `
                <div class="modal-content">
                    <span class="close" onclick="this.closest('.modal').remove()">&times;</span>
                    <h2>${modelData.name} Details</h2>
                    <div class="model-detail-content">
                        <div class="detail-section">
                            <h4>Annotations</h4>
                            ${modelData.annotations.map(ann => 
                                `<span class="annotation-tag">@${ann}</span>`
                            ).join('')}
                        </div>
                        <div class="detail-section">
                            <h4>Relationships</h4>
                            ${modelData.relationships.map(rel => 
                                `<div class="relationship-item">
                                    <span class="relationship-type">${rel.type}</span>: ${rel.target}
                                </div>`
                            ).join('')}
                        </div>
                    </div>
                    <div class="detail-section">
                        <h4>Fields (${modelData.fields.length})</h4>
                        <div class="field-analysis">
                            ${modelData.fields.map(field => 
                                `<div class="field-item">
                                    <div>
                                        <div class="field-name">${field.name}</div>
                                        <div class="field-type">${field.type}</div>
                                    </div>
                                    <div class="field-strategy">${field.mock_strategy}</div>
                                </div>`
                            ).join('')}
                        </div>
                    </div>
                </div>
            `;
            document.body.appendChild(modal);
        }
        
        function showMockCode(mockCode, modelName) {
            const modal = document.createElement('div');
            modal.className = 'modal';
            modal.innerHTML = `
                <div class="modal-content">
                    <span class="close" onclick="this.closest('.modal').remove()">&times;</span>
                    <h2>Mock Code for ${modelName}</h2>
                    <pre><code>${mockCode}</code></pre>
                    <button onclick="copyToClipboard(this.previousElementSibling.textContent)">
                        Copy to Clipboard
                    </button>
                </div>
            `;
            document.body.appendChild(modal);
        }
        
        function showFactoryCode(factoryCode, modelName) {
            const modal = document.createElement('div');
            modal.className = 'modal';
            modal.innerHTML = `
                <div class="modal-content">
                    <span class="close" onclick="this.closest('.modal').remove()">&times;</span>
                    <h2>Test Factory for ${modelName}</h2>
                    <pre><code>${factoryCode}</code></pre>
                    <button onclick="copyToClipboard(this.previousElementSibling.textContent)">
                        Copy to Clipboard
                    </button>
                </div>
            `;
            document.body.appendChild(modal);
        }
        
        function copyToClipboard(text) {
            navigator.clipboard.writeText(text).then(function() {
                alert('Code copied to clipboard!');
            }, function(err) {
                console.error('Could not copy text: ', err);
            });
        }
        
        // Initialize the first tab as active
        document.addEventListener('DOMContentLoaded', function() {
            switchTab('entities');
        });
    </script>
</body>
</html>
        """
    
    def run(self, host: str = '0.0.0.0', port: int = 5000, debug: bool = False):
        """Run the Flask-SocketIO application"""
        print(f"🚀 Starting Mock Framework UI on http://{host}:{port}")
        print("📊 Real-time dependency analysis and mock management interface")
        print("🎭 Generate and configure mocks for comprehensive acceptance testing")
        
        self.socketio.run(self.app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)


def main():
    """Example usage of the Mock Framework UI"""
    
    # Initialize knowledge store
    knowledge_store = KnowledgeStore()
    
    # Initialize Mock Framework UI
    mock_ui = MockFrameworkUI(knowledge_store, "test-api-key")
    
    # Run the web interface
    mock_ui.run(debug=True)


if __name__ == "__main__":
    main()