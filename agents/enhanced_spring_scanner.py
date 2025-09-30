"""
Enhanced Spring Repository Scanner
Focuses on controllers, models, and Swagger/OpenAPI documentation with AI integration
"""

import re
import json
from typing import Dict, List, Set, Optional, Tuple
from dataclasses import dataclass, asdict
from pathlib import Path
import yaml

from endpoint_extractor import SpringEndpoint
from ai_explainer import AIEndpointExplainer


@dataclass
class SwaggerEndpoint:
    """Represents endpoint information from Swagger/OpenAPI"""
    path: str
    method: str
    summary: str
    description: str
    parameters: List[Dict]
    responses: Dict[str, Dict]
    tags: List[str]
    operation_id: str


@dataclass
class ModelClass:
    """Represents a model/entity class"""
    name: str
    package: str
    file_path: str
    fields: List[Dict]
    annotations: List[str]
    relationships: List[Dict]  # JPA relationships
    validation_annotations: List[Dict]
    swagger_annotations: List[Dict]


@dataclass
class ControllerClass:
    """Enhanced controller class information"""
    name: str
    package: str
    file_path: str
    base_path: str
    endpoints: List[SpringEndpoint]
    swagger_annotations: List[Dict]
    security_annotations: List[str]
    exception_handlers: List[Dict]


class EnhancedSpringScanner:
    """Enhanced scanner for Spring projects with focus on testing requirements"""
    
    def __init__(self, openai_api_key: Optional[str] = None):
        self.openai_api_key = openai_api_key
        if openai_api_key:
            self.ai_explainer = AIEndpointExplainer(openai_api_key)
        
        # Swagger/OpenAPI annotations
        self.swagger_annotations = {
            'Api', 'ApiOperation', 'ApiParam', 'ApiResponse', 'ApiResponses',
            'ApiModel', 'ApiModelProperty', 'Schema', 'Operation', 'Parameter',
            'RequestBody', 'ApiResponse', 'Tag', 'Hidden'
        }
        
        # JPA/Hibernate annotations
        self.jpa_annotations = {
            'Entity', 'Table', 'Id', 'GeneratedValue', 'Column', 'JoinColumn',
            'OneToMany', 'ManyToOne', 'ManyToMany', 'OneToOne', 'JoinTable',
            'ForeignKey', 'Index', 'UniqueConstraint'
        }
        
        # Validation annotations
        self.validation_annotations = {
            'NotNull', 'NotEmpty', 'NotBlank', 'Size', 'Min', 'Max', 'Email',
            'Pattern', 'Valid', 'AssertTrue', 'AssertFalse', 'DecimalMax', 'DecimalMin'
        }
    
    def scan_repository(self, project_path: str, java_files_content: Dict[str, str]) -> Dict:
        """
        Enhanced repository scanning focusing on controllers, models, and API documentation
        
        Args:
            project_path: Path to the Spring project
            java_files_content: Dictionary of file contents
            
        Returns:
            Comprehensive repository analysis
        """
        print("🔍 Starting enhanced repository scanning...")
        
        # Extract controllers with enhanced information
        controllers = self._extract_enhanced_controllers(java_files_content)
        print(f"🎮 Found {len(controllers)} controller classes")
        
        # Extract model classes
        models = self._extract_model_classes(java_files_content)
        print(f"📊 Found {len(models)} model classes")
        
        # Find and parse Swagger/OpenAPI documentation
        swagger_info = self._extract_swagger_documentation(project_path)
        print(f"📋 Found Swagger documentation: {swagger_info['found']}")
        
        # Generate comprehensive endpoint documentation using AI
        endpoint_docs = self._generate_comprehensive_docs(controllers, models, java_files_content)
        print(f"📝 Generated AI documentation for {len(endpoint_docs)} endpoints")
        
        # Extract security configuration
        security_config = self._extract_security_configuration(java_files_content)
        print(f"🔐 Security configuration analyzed")
        
        return {
            'controllers': controllers,
            'models': models,
            'swagger_info': swagger_info,
            'endpoint_documentation': endpoint_docs,
            'security_configuration': security_config,
            'test_scenarios': self._generate_test_scenarios(controllers, models),
            'api_contract': self._build_api_contract(controllers, models, swagger_info)
        }
    
    def _extract_enhanced_controllers(self, java_files_content: Dict[str, str]) -> List[ControllerClass]:
        """Extract enhanced controller information"""
        controllers = []
        
        for file_path, content in java_files_content.items():
            if self._is_controller_class(content):
                controller = self._parse_enhanced_controller(file_path, content)
                if controller:
                    controllers.append(controller)
        
        return controllers
    
    def _parse_enhanced_controller(self, file_path: str, content: str) -> Optional[ControllerClass]:
        """Parse controller with enhanced information"""
        
        # Extract basic class information
        class_match = re.search(r'(?:public\s+)?class\s+(\w+)', content)
        if not class_match:
            return None
        
        class_name = class_match.group(1)
        
        # Extract package
        package_match = re.search(r'package\s+([\w\.]+)\s*;', content)
        package = package_match.group(1) if package_match else ""
        
        # Extract base path
        base_path = self._extract_controller_base_path(content)
        
        # Extract endpoints (reuse existing logic)
        from endpoint_extractor import SpringEndpointExtractor
        extractor = SpringEndpointExtractor()
        endpoints = extractor._extract_class_endpoints(file_path, content)
        
        # Extract Swagger annotations
        swagger_annotations = self._extract_swagger_annotations(content)
        
        # Extract security annotations
        security_annotations = self._extract_security_annotations(content)
        
        # Extract exception handlers
        exception_handlers = self._extract_exception_handlers(content)
        
        return ControllerClass(
            name=class_name,
            package=package,
            file_path=file_path,
            base_path=base_path,
            endpoints=endpoints,
            swagger_annotations=swagger_annotations,
            security_annotations=security_annotations,
            exception_handlers=exception_handlers
        )
    
    def _extract_model_classes(self, java_files_content: Dict[str, str]) -> List[ModelClass]:
        """Extract model/entity classes"""
        models = []
        
        for file_path, content in java_files_content.items():
            if self._is_model_class(content):
                model = self._parse_model_class(file_path, content)
                if model:
                    models.append(model)
        
        return models
    
    def _parse_model_class(self, file_path: str, content: str) -> Optional[ModelClass]:
        """Parse model class with detailed field information"""
        
        # Extract class name
        class_match = re.search(r'(?:public\s+)?class\s+(\w+)', content)
        if not class_match:
            return None
        
        class_name = class_match.group(1)
        
        # Extract package
        package_match = re.search(r'package\s+([\w\.]+)\s*;', content)
        package = package_match.group(1) if package_match else ""
        
        # Extract fields with annotations
        fields = self._extract_model_fields(content)
        
        # Extract class-level annotations
        annotations = self._extract_class_annotations(content)
        
        # Extract JPA relationships
        relationships = self._extract_jpa_relationships(content)
        
        # Extract validation annotations
        validation_annotations = self._extract_validation_annotations(content)
        
        # Extract Swagger annotations
        swagger_annotations = self._extract_swagger_annotations(content)
        
        return ModelClass(
            name=class_name,
            package=package,
            file_path=file_path,
            fields=fields,
            annotations=annotations,
            relationships=relationships,
            validation_annotations=validation_annotations,
            swagger_annotations=swagger_annotations
        )
    
    def _extract_swagger_documentation(self, project_path: str) -> Dict:
        """Extract Swagger/OpenAPI documentation"""
        project_root = Path(project_path)
        swagger_info = {'found': False, 'type': None, 'content': None, 'endpoints': []}
        
        # Look for OpenAPI/Swagger files
        swagger_files = [
            'swagger.json', 'swagger.yaml', 'swagger.yml',
            'openapi.json', 'openapi.yaml', 'openapi.yml',
            'api-docs.json', 'api-docs.yaml'
        ]
        
        # Check in common locations
        search_paths = [
            project_root,
            project_root / 'src' / 'main' / 'resources',
            project_root / 'src' / 'main' / 'resources' / 'static',
            project_root / 'docs',
            project_root / 'api-docs'
        ]
        
        for search_path in search_paths:
            if not search_path.exists():
                continue
                
            for swagger_file in swagger_files:
                swagger_path = search_path / swagger_file
                if swagger_path.exists():
                    try:
                        with open(swagger_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                        
                        # Parse based on file type
                        if swagger_file.endswith('.json'):
                            swagger_data = json.loads(content)
                            swagger_info['type'] = 'json'
                        else:
                            swagger_data = yaml.safe_load(content)
                            swagger_info['type'] = 'yaml'
                        
                        swagger_info['found'] = True
                        swagger_info['content'] = swagger_data
                        swagger_info['endpoints'] = self._parse_swagger_endpoints(swagger_data)
                        swagger_info['file_path'] = str(swagger_path)
                        
                        return swagger_info
                        
                    except Exception as e:
                        print(f"Error parsing {swagger_path}: {e}")
        
        return swagger_info
    
    def _parse_swagger_endpoints(self, swagger_data: Dict) -> List[SwaggerEndpoint]:
        """Parse endpoints from Swagger/OpenAPI specification"""
        endpoints = []
        
        paths = swagger_data.get('paths', {})
        
        for path, path_info in paths.items():
            for method, operation in path_info.items():
                if method.lower() in ['get', 'post', 'put', 'delete', 'patch', 'options', 'head']:
                    endpoint = SwaggerEndpoint(
                        path=path,
                        method=method.upper(),
                        summary=operation.get('summary', ''),
                        description=operation.get('description', ''),
                        parameters=operation.get('parameters', []),
                        responses=operation.get('responses', {}),
                        tags=operation.get('tags', []),
                        operation_id=operation.get('operationId', '')
                    )
                    endpoints.append(endpoint)
        
        return endpoints
    
    def _generate_comprehensive_docs(self, controllers: List[ControllerClass], 
                                   models: List[ModelClass], 
                                   java_files_content: Dict[str, str]) -> Dict:
        """Generate comprehensive endpoint documentation using AI"""
        
        if not self.ai_explainer:
            return {'error': 'OpenAI API key not provided'}
        
        endpoint_docs = {}
        
        for controller in controllers:
            for endpoint in controller.endpoints:
                # Gather comprehensive context
                context = self._gather_endpoint_context(endpoint, controller, models, java_files_content)
                
                # Generate AI documentation
                doc = self._generate_ai_documentation(endpoint, context)
                
                endpoint_key = f"{endpoint.http_method.value}:{endpoint.full_path}"
                endpoint_docs[endpoint_key] = doc
        
        return endpoint_docs
    
    def _gather_endpoint_context(self, endpoint: SpringEndpoint, controller: ControllerClass,
                                models: List[ModelClass], java_files_content: Dict[str, str]) -> Dict:
        """Gather comprehensive context for AI analysis"""
        
        context = {
            'endpoint': asdict(endpoint),
            'controller': asdict(controller),
            'related_models': [],
            'security_context': [],
            'validation_rules': [],
            'business_logic': ""
        }
        
        # Find related models
        parameter_types = [param.type for param in endpoint.parameters]
        return_type = endpoint.return_type
        
        for model in models:
            if (model.name in parameter_types or 
                model.name in return_type or 
                any(model.name in pt for pt in parameter_types)):
                context['related_models'].append(asdict(model))
        
        # Extract method body for business logic analysis
        if endpoint.file_path in java_files_content:
            content = java_files_content[endpoint.file_path]
            method_body = self._extract_method_body(content, endpoint.method_name)
            context['business_logic'] = method_body
        
        return context
    
    def _generate_ai_documentation(self, endpoint: SpringEndpoint, context: Dict) -> Dict:
        """Generate AI-powered endpoint documentation"""
        
        prompt = f"""Analyze this Spring REST endpoint for comprehensive test documentation:

**Endpoint**: {endpoint.http_method.value} {endpoint.full_path}
**Method**: {endpoint.method_name}
**Controller**: {context['controller']['name']}

**Parameters**:
{json.dumps([asdict(p) for p in endpoint.parameters], indent=2)}

**Return Type**: {endpoint.return_type}

**Related Models**:
{json.dumps(context['related_models'], indent=2)}

**Method Body**:
```java
{context['business_logic']}
```

Please provide:
1. Business purpose and functionality
2. Input validation requirements
3. Expected behavior and edge cases
4. Security considerations
5. Test scenarios (positive and negative)
6. Sample request/response data
7. Error conditions and handling

Format as JSON with clear sections."""

        try:
            import openai
            response = openai.ChatCompletion.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are an expert Spring Boot developer and test architect. Provide comprehensive endpoint analysis for acceptance testing."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=2000,
                temperature=0.3
            )
            
            analysis = response.choices[0].message.content
            
            # Try to parse as JSON, fallback to text
            try:
                return json.loads(analysis)
            except:
                return {'analysis': analysis, 'format': 'text'}
                
        except Exception as e:
            return {'error': f"AI analysis failed: {str(e)}"}
    
    def _extract_security_configuration(self, java_files_content: Dict[str, str]) -> Dict:
        """Extract security configuration information"""
        
        security_config = {
            'security_enabled': False,
            'authentication_methods': [],
            'authorization_rules': [],
            'cors_configuration': {},
            'csrf_protection': True,
            'security_headers': []
        }
        
        for file_path, content in java_files_content.items():
            # Check for Spring Security configuration
            if '@EnableWebSecurity' in content or '@EnableGlobalMethodSecurity' in content:
                security_config['security_enabled'] = True
            
            # Extract authentication methods
            if '@EnableJwtTokenStore' in content or 'JwtTokenStore' in content:
                security_config['authentication_methods'].append('JWT')
            
            if '@EnableOAuth2Sso' in content or 'OAuth2' in content:
                security_config['authentication_methods'].append('OAuth2')
            
            # Extract CORS configuration
            cors_match = re.search(r'@CrossOrigin[^)]*\)', content)
            if cors_match:
                security_config['cors_configuration'] = self._parse_cors_annotation(cors_match.group(0))
        
        return security_config
    
    def _generate_test_scenarios(self, controllers: List[ControllerClass], models: List[ModelClass]) -> List[Dict]:
        """Generate comprehensive test scenarios"""
        
        test_scenarios = []
        
        for controller in controllers:
            for endpoint in controller.endpoints:
                # Basic CRUD scenarios
                scenarios = self._generate_crud_scenarios(endpoint)
                
                # Security scenarios
                scenarios.extend(self._generate_security_scenarios(endpoint))
                
                # Validation scenarios
                scenarios.extend(self._generate_validation_scenarios(endpoint, models))
                
                # Performance scenarios
                scenarios.extend(self._generate_performance_scenarios(endpoint))
                
                test_scenarios.extend(scenarios)
        
        return test_scenarios
    
    def _build_api_contract(self, controllers: List[ControllerClass], 
                          models: List[ModelClass], swagger_info: Dict) -> Dict:
        """Build comprehensive API contract for testing"""
        
        contract = {
            'version': '1.0',
            'base_url': self._extract_base_url(controllers),
            'endpoints': [],
            'models': [],
            'authentication': {},
            'error_codes': {}
        }
        
        # Build endpoint contracts
        for controller in controllers:
            for endpoint in controller.endpoints:
                endpoint_contract = {
                    'path': endpoint.full_path,
                    'method': endpoint.http_method.value,
                    'parameters': [asdict(p) for p in endpoint.parameters],
                    'request_body': self._extract_request_body_schema(endpoint, models),
                    'responses': self._extract_response_schemas(endpoint, models),
                    'security_required': self._is_security_required(endpoint),
                    'rate_limits': self._extract_rate_limits(endpoint)
                }
                contract['endpoints'].append(endpoint_contract)
        
        # Build model contracts
        for model in models:
            model_contract = {
                'name': model.name,
                'fields': model.fields,
                'validation_rules': model.validation_annotations,
                'relationships': model.relationships
            }
            contract['models'].append(model_contract)
        
        return contract
    
    # Helper methods
    def _is_controller_class(self, content: str) -> bool:
        """Check if class is a Spring controller"""
        return '@Controller' in content or '@RestController' in content
    
    def _is_model_class(self, content: str) -> bool:
        """Check if class is a model/entity"""
        return ('@Entity' in content or 
                '@Document' in content or 
                '@Table' in content or
                any(annotation in content for annotation in self.validation_annotations))
    
    def _extract_controller_base_path(self, content: str) -> str:
        """Extract controller base path"""
        mapping_match = re.search(r'@RequestMapping\s*\([^)]*(?:value\s*=\s*["\']([^"\']+)["\']|["\']([^"\']+)["\'])', content)
        if mapping_match:
            return mapping_match.group(1) or mapping_match.group(2) or ""
        return ""
    
    def _extract_swagger_annotations(self, content: str) -> List[Dict]:
        """Extract Swagger annotations"""
        annotations = []
        for annotation in self.swagger_annotations:
            pattern = f'@{annotation}\\s*\\([^)]*\\)'
            matches = re.findall(pattern, content)
            for match in matches:
                annotations.append({'name': annotation, 'value': match})
        return annotations
    
    def _extract_security_annotations(self, content: str) -> List[str]:
        """Extract security-related annotations"""
        security_annotations = ['PreAuthorize', 'PostAuthorize', 'Secured', 'RolesAllowed']
        found_annotations = []
        
        for annotation in security_annotations:
            if f'@{annotation}' in content:
                found_annotations.append(annotation)
        
        return found_annotations
    
    def _extract_exception_handlers(self, content: str) -> List[Dict]:
        """Extract exception handler methods"""
        handlers = []
        handler_pattern = r'@ExceptionHandler\s*\([^)]*\)\s*public\s+[^{]+\{[^}]+\}'
        matches = re.findall(handler_pattern, content, re.DOTALL)
        
        for match in matches:
            handlers.append({'handler': match})
        
        return handlers
    
    def _extract_model_fields(self, content: str) -> List[Dict]:
        """Extract model fields with annotations"""
        fields = []
        field_pattern = r'(@[^;]+)?\s*(?:private|protected|public)\s+([^;]+);'
        matches = re.findall(field_pattern, content, re.MULTILINE)
        
        for annotation, field_def in matches:
            field_parts = field_def.strip().split()
            if len(field_parts) >= 2:
                field_type = ' '.join(field_parts[:-1])
                field_name = field_parts[-1]
                
                fields.append({
                    'name': field_name,
                    'type': field_type,
                    'annotations': annotation.strip() if annotation else ''
                })
        
        return fields
    
    def _extract_class_annotations(self, content: str) -> List[str]:
        """Extract class-level annotations"""
        annotations = []
        annotation_pattern = r'@(\w+)(?:\([^)]*\))?'
        
        # Find annotations before class declaration
        class_match = re.search(r'class\s+\w+', content)
        if class_match:
            before_class = content[:class_match.start()]
            matches = re.findall(annotation_pattern, before_class)
            annotations.extend(matches)
        
        return list(set(annotations))  # Remove duplicates
    
    def _extract_jpa_relationships(self, content: str) -> List[Dict]:
        """Extract JPA relationship annotations"""
        relationships = []
        
        for annotation in ['OneToMany', 'ManyToOne', 'ManyToMany', 'OneToOne']:
            pattern = f'@{annotation}\\s*\\([^)]*\\)'
            matches = re.findall(pattern, content)
            for match in matches:
                relationships.append({'type': annotation, 'definition': match})
        
        return relationships
    
    def _extract_validation_annotations(self, content: str) -> List[Dict]:
        """Extract validation annotations"""
        validations = []
        
        for annotation in self.validation_annotations:
            pattern = f'@{annotation}\\s*(?:\\([^)]*\\))?'
            matches = re.findall(pattern, content)
            for match in matches:
                validations.append({'type': annotation, 'definition': match})
        
        return validations
    
    def _extract_method_body(self, content: str, method_name: str) -> str:
        """Extract method body for analysis"""
        pattern = f'{method_name}\\s*\\([^)]*\\)\\s*\\{{([^}}]*(?:\\{{[^}}]*\\}}[^}}]*)*)\\}}'
        match = re.search(pattern, content, re.DOTALL)
        return match.group(1).strip() if match else ""
    
    def _parse_cors_annotation(self, cors_annotation: str) -> Dict:
        """Parse CORS annotation"""
        # Simplified CORS parsing
        return {'raw': cors_annotation}
    
    def _generate_crud_scenarios(self, endpoint: SpringEndpoint) -> List[Dict]:
        """Generate CRUD test scenarios"""
        scenarios = []
        
        if endpoint.http_method.value == 'GET':
            scenarios.append({
                'type': 'positive',
                'scenario': f'Successfully retrieve data from {endpoint.full_path}',
                'expected_status': 200
            })
            scenarios.append({
                'type': 'negative',
                'scenario': f'Handle not found for {endpoint.full_path}',
                'expected_status': 404
            })
        
        elif endpoint.http_method.value == 'POST':
            scenarios.append({
                'type': 'positive',
                'scenario': f'Successfully create resource at {endpoint.full_path}',
                'expected_status': 201
            })
            scenarios.append({
                'type': 'negative',
                'scenario': f'Handle validation errors for {endpoint.full_path}',
                'expected_status': 400
            })
        
        return scenarios
    
    def _generate_security_scenarios(self, endpoint: SpringEndpoint) -> List[Dict]:
        """Generate security test scenarios"""
        return [
            {
                'type': 'security',
                'scenario': f'Test unauthorized access to {endpoint.full_path}',
                'expected_status': 401
            },
            {
                'type': 'security',
                'scenario': f'Test forbidden access to {endpoint.full_path}',
                'expected_status': 403
            }
        ]
    
    def _generate_validation_scenarios(self, endpoint: SpringEndpoint, models: List[ModelClass]) -> List[Dict]:
        """Generate validation test scenarios"""
        scenarios = []
        
        for param in endpoint.parameters:
            if param.annotation == 'RequestBody':
                scenarios.append({
                    'type': 'validation',
                    'scenario': f'Test invalid {param.type} data for {endpoint.full_path}',
                    'expected_status': 400
                })
        
        return scenarios
    
    def _generate_performance_scenarios(self, endpoint: SpringEndpoint) -> List[Dict]:
        """Generate performance test scenarios"""
        return [
            {
                'type': 'performance',
                'scenario': f'Test response time for {endpoint.full_path}',
                'expected_response_time': '< 2 seconds'
            }
        ]
    
    def _extract_base_url(self, controllers: List[ControllerClass]) -> str:
        """Extract common base URL"""
        return "http://localhost:8080"  # Default Spring Boot
    
    def _extract_request_body_schema(self, endpoint: SpringEndpoint, models: List[ModelClass]) -> Dict:
        """Extract request body schema"""
        for param in endpoint.parameters:
            if param.annotation == 'RequestBody':
                for model in models:
                    if model.name == param.type:
                        return {'type': param.type, 'schema': asdict(model)}
        return {}
    
    def _extract_response_schemas(self, endpoint: SpringEndpoint, models: List[ModelClass]) -> Dict:
        """Extract response schemas"""
        schemas = {}
        
        for model in models:
            if model.name in endpoint.return_type:
                schemas['200'] = {'type': endpoint.return_type, 'schema': asdict(model)}
        
        return schemas
    
    def _is_security_required(self, endpoint: SpringEndpoint) -> bool:
        """Check if endpoint requires security"""
        # This would be enhanced based on security annotations
        return True  # Default assumption
    
    def _extract_rate_limits(self, endpoint: SpringEndpoint) -> Dict:
        """Extract rate limiting information"""
        return {}  # Placeholder


if __name__ == "__main__":
    scanner = EnhancedSpringScanner("your-openai-api-key")
    print("Enhanced Spring Scanner initialized")