"""
Gherkin Feature Generator
AI-powered generator for Gherkin feature files from Spring endpoints
"""

import json
import re
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path

from enhanced_spring_scanner import ControllerClass, ModelClass
from endpoint_extractor import SpringEndpoint
from knowledge_store import KnowledgeStore


@dataclass
class GherkinScenario:
    """Represents a Gherkin scenario"""
    name: str
    scenario_type: str  # 'positive', 'negative', 'security', 'performance'
    given_steps: List[str]
    when_steps: List[str]
    then_steps: List[str]
    background_steps: List[str] = None
    examples: List[Dict] = None
    tags: List[str] = None


@dataclass
class GherkinFeature:
    """Represents a complete Gherkin feature file"""
    feature_name: str
    feature_description: str
    background: List[str]
    scenarios: List[GherkinScenario]
    tags: List[str]
    endpoint_path: str
    controller_name: str


class GherkinFeatureGenerator:
    """Generates comprehensive Gherkin feature files using AI"""
    
    def __init__(self, openai_api_key: str, knowledge_store: KnowledgeStore):
        self.openai_api_key = openai_api_key
        self.knowledge_store = knowledge_store
        
        # Gherkin templates for different scenario types
        self.scenario_templates = {
            'get_positive': {
                'given': ['the API is available', 'valid authentication credentials are provided'],
                'when': ['a GET request is made to "{endpoint}"'],
                'then': ['the response status should be 200', 'the response should contain valid data']
            },
            'get_negative': {
                'given': ['the API is available'],
                'when': ['a GET request is made to "{endpoint}" with invalid parameters'],
                'then': ['the response status should be 404 or 400']
            },
            'post_positive': {
                'given': ['the API is available', 'valid authentication credentials are provided'],
                'when': ['a POST request is made to "{endpoint}" with valid data'],
                'then': ['the response status should be 201', 'the created resource should be returned']
            },
            'post_negative': {
                'given': ['the API is available'],
                'when': ['a POST request is made to "{endpoint}" with invalid data'],
                'then': ['the response status should be 400', 'validation errors should be returned']
            },
            'security': {
                'given': ['the API is available'],
                'when': ['a request is made to "{endpoint}" without authentication'],
                'then': ['the response status should be 401']
            }
        }
    
    def generate_features_for_project(self, controllers: List[ControllerClass], 
                                    models: List[ModelClass],
                                    project_analysis: Dict) -> List[GherkinFeature]:
        """Generate Gherkin features for entire project"""
        
        print("🥒 Generating Gherkin features for project...")
        features = []
        
        for controller in controllers:
            print(f"   Processing controller: {controller.name}")
            
            # Group endpoints by resource/feature
            endpoint_groups = self._group_endpoints_by_resource(controller.endpoints)
            
            for resource_name, resource_endpoints in endpoint_groups.items():
                feature = self._generate_feature_for_resource(
                    resource_name, resource_endpoints, controller, models, project_analysis
                )
                if feature:
                    features.append(feature)
        
        print(f"🎯 Generated {len(features)} feature files")
        return features
    
    def _group_endpoints_by_resource(self, endpoints: List[SpringEndpoint]) -> Dict[str, List[SpringEndpoint]]:
        """Group endpoints by resource type for logical feature organization"""
        
        groups = {}
        
        for endpoint in endpoints:
            # Extract resource name from path
            path_parts = endpoint.full_path.strip('/').split('/')
            
            # Find the main resource (usually the first non-parameter part)
            resource_name = "unknown"
            for part in path_parts:
                if not part.startswith('{') and not part.startswith(':'):
                    resource_name = part.title()
                    break
            
            # Handle special cases
            if 'api' in path_parts:
                try:
                    api_index = path_parts.index('api')
                    if api_index + 1 < len(path_parts):
                        next_part = path_parts[api_index + 1]
                        if not next_part.startswith('{'):
                            resource_name = next_part.title()
                except ValueError:
                    pass
            
            if resource_name not in groups:
                groups[resource_name] = []
            
            groups[resource_name].append(endpoint)
        
        return groups
    
    def _generate_feature_for_resource(self, resource_name: str, 
                                     endpoints: List[SpringEndpoint],
                                     controller: ControllerClass,
                                     models: List[ModelClass],
                                     project_analysis: Dict) -> Optional[GherkinFeature]:
        """Generate a feature file for a specific resource"""
        
        # Generate AI-powered feature using comprehensive context
        feature_data = self._generate_ai_feature(resource_name, endpoints, controller, models, project_analysis)
        
        if not feature_data:
            return None
        
        # Parse AI response into structured feature
        return self._parse_ai_feature_response(feature_data, resource_name, endpoints, controller.name)
    
    def _generate_ai_feature(self, resource_name: str, endpoints: List[SpringEndpoint],
                           controller: ControllerClass, models: List[ModelClass],
                           project_analysis: Dict) -> Optional[Dict]:
        """Generate feature using AI with comprehensive context"""
        
        # Check cache first
        cache_key = f"{resource_name}_{len(endpoints)}_{controller.name}"
        cached_analysis = self.knowledge_store.get_ai_analysis(cache_key, "gherkin_feature")
        
        if cached_analysis:
            print(f"   Using cached feature for {resource_name}")
            return cached_analysis['analysis']
        
        # Prepare comprehensive context
        context = self._prepare_feature_context(resource_name, endpoints, controller, models, project_analysis)
        
        # Generate AI prompt
        prompt = self._create_feature_generation_prompt(context)
        
        try:
            import openai
            openai.api_key = self.openai_api_key
            
            response = openai.ChatCompletion.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": self._get_feature_system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=3000,
                temperature=0.3
            )
            
            feature_content = response.choices[0].message.content
            
            # Parse and validate the response
            feature_data = self._parse_ai_response(feature_content)
            
            # Cache the result
            self.knowledge_store.store_ai_analysis(
                cache_key, "gherkin_feature", context, feature_data, 0.9
            )
            
            return feature_data
            
        except Exception as e:
            print(f"   AI feature generation failed for {resource_name}: {e}")
            return self._generate_fallback_feature(resource_name, endpoints)
    
    def _prepare_feature_context(self, resource_name: str, endpoints: List[SpringEndpoint],
                               controller: ControllerClass, models: List[ModelClass],
                               project_analysis: Dict) -> Dict:
        """Prepare comprehensive context for AI feature generation"""
        
        context = {
            'resource_name': resource_name,
            'controller_name': controller.name,
            'base_path': controller.base_path,
            'endpoints': [],
            'models': [],
            'security_config': project_analysis.get('security_configuration', {}),
            'swagger_info': project_analysis.get('swagger_info', {}),
            'business_domain': self._extract_business_domain(controller, endpoints)
        }
        
        # Add endpoint details
        for endpoint in endpoints:
            endpoint_info = {
                'method': endpoint.http_method.value,
                'path': endpoint.full_path,
                'method_name': endpoint.method_name,
                'parameters': [
                    {
                        'name': p.name,
                        'type': p.type,
                        'annotation': p.annotation,
                        'required': p.required
                    } for p in endpoint.parameters
                ],
                'return_type': endpoint.return_type,
                'annotations': endpoint.annotations
            }
            context['endpoints'].append(endpoint_info)
        
        # Add related models
        parameter_types = set()
        return_types = set()
        
        for endpoint in endpoints:
            for param in endpoint.parameters:
                parameter_types.add(param.type)
            return_types.add(endpoint.return_type)
        
        all_types = parameter_types.union(return_types)
        
        for model in models:
            if any(model.name in type_name for type_name in all_types):
                model_info = {
                    'name': model.name,
                    'fields': model.fields,
                    'validation_rules': model.validation_annotations,
                    'relationships': model.relationships
                }
                context['models'].append(model_info)
        
        return context
    
    def _create_feature_generation_prompt(self, context: Dict) -> str:
        """Create comprehensive prompt for AI feature generation"""
        
        prompt = f"""Generate comprehensive Gherkin feature files for the {context['resource_name']} resource.

**Resource Information:**
- Resource Name: {context['resource_name']}
- Controller: {context['controller_name']}
- Base Path: {context['base_path']}
- Business Domain: {context['business_domain']}

**Available Endpoints:**
"""
        
        for endpoint in context['endpoints']:
            prompt += f"""
- {endpoint['method']} {endpoint['path']} ({endpoint['method_name']})
  Parameters: {endpoint['parameters']}
  Returns: {endpoint['return_type']}
"""
        
        prompt += f"""

**Data Models:**
"""
        for model in context['models']:
            prompt += f"""
- {model['name']}: {[f['name'] + ':' + f['type'] for f in model['fields']]}
"""
        
        prompt += f"""

**Security Configuration:**
{json.dumps(context['security_config'], indent=2)}

Please generate a comprehensive Gherkin feature file that includes:

1. **Feature Description**: Clear business-focused description
2. **Background**: Common setup steps for all scenarios
3. **Positive Scenarios**: Happy path testing for each endpoint
4. **Negative Scenarios**: Error handling and validation testing
5. **Security Scenarios**: Authentication and authorization testing
6. **Edge Cases**: Boundary conditions and unusual inputs
7. **Data-Driven Scenarios**: Use scenario outlines with examples where appropriate

**Requirements:**
- Use realistic business language, not technical jargon
- Include proper Given/When/Then structure
- Add appropriate tags for test organization
- Include parameter validation scenarios
- Cover all HTTP status codes that endpoints can return
- Use data tables and scenario outlines for comprehensive testing
- Include realistic test data examples

**Output Format:**
Provide the response as a JSON object with this structure:
```json
{{
  "feature_name": "Resource Management",
  "feature_description": "As a user I want to...",
  "tags": ["@resource", "@api"],
  "background": ["Given step", "And another step"],
  "scenarios": [
    {{
      "name": "Scenario name",
      "type": "positive|negative|security|edge_case",
      "tags": ["@scenario_tag"],
      "given": ["Given step"],
      "when": ["When step"],
      "then": ["Then step"],
      "examples": [
        {{"param1": "value1", "param2": "value2"}},
        {{"param1": "value3", "param2": "value4"}}
      ]
    }}
  ]
}}
```

Generate comprehensive scenarios that would catch real bugs and ensure proper API behavior."""
        
        return prompt
    
    def _get_feature_system_prompt(self) -> str:
        """Get system prompt for feature generation"""
        return """You are an expert BDD (Behavior-Driven Development) test architect and Spring Boot application analyst. 

Your expertise includes:
- Writing comprehensive Gherkin feature files
- Understanding REST API testing patterns
- Creating realistic test scenarios that catch real bugs
- Business domain analysis for meaningful test descriptions
- Test data generation and edge case identification
- Security and performance testing considerations

Generate feature files that:
- Use business-friendly language
- Cover comprehensive test scenarios
- Include proper error handling tests
- Follow BDD best practices
- Are immediately executable with step definitions
- Include realistic and varied test data

Focus on creating tests that would be valuable in a real-world application."""
    
    def _parse_ai_response(self, response_content: str) -> Dict:
        """Parse AI response into structured feature data"""
        
        # Try to extract JSON from the response
        json_match = re.search(r'```json\s*(\{.*?\})\s*```', response_content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try to parse the entire response as JSON
        try:
            return json.loads(response_content)
        except json.JSONDecodeError:
            pass
        
        # Fallback: extract feature information using regex
        return self._extract_feature_from_text(response_content)
    
    def _parse_ai_feature_response(self, feature_data: Dict, resource_name: str, 
                                 endpoints: List[SpringEndpoint], controller_name: str) -> GherkinFeature:
        """Parse AI feature response into GherkinFeature object"""
        
        scenarios = []
        
        for scenario_data in feature_data.get('scenarios', []):
            scenario = GherkinScenario(
                name=scenario_data.get('name', 'Unnamed Scenario'),
                scenario_type=scenario_data.get('type', 'positive'),
                given_steps=scenario_data.get('given', []),
                when_steps=scenario_data.get('when', []),
                then_steps=scenario_data.get('then', []),
                examples=scenario_data.get('examples', []),
                tags=scenario_data.get('tags', [])
            )
            scenarios.append(scenario)
        
        return GherkinFeature(
            feature_name=feature_data.get('feature_name', f'{resource_name} Management'),
            feature_description=feature_data.get('feature_description', f'Testing {resource_name} API'),
            background=feature_data.get('background', []),
            scenarios=scenarios,
            tags=feature_data.get('tags', []),
            endpoint_path=endpoints[0].full_path if endpoints else '',
            controller_name=controller_name
        )
    
    def _generate_fallback_feature(self, resource_name: str, endpoints: List[SpringEndpoint]) -> Dict:
        """Generate fallback feature when AI fails"""
        
        scenarios = []
        
        for endpoint in endpoints:
            # Positive scenario
            scenarios.append({
                'name': f'Successfully {endpoint.method_name.replace("_", " ")}',
                'type': 'positive',
                'given': ['the API is available', 'valid authentication is provided'],
                'when': [f'a {endpoint.http_method.value} request is made to "{endpoint.full_path}"'],
                'then': ['the response should be successful', 'valid data should be returned'],
                'tags': ['@positive']
            })
            
            # Negative scenario
            scenarios.append({
                'name': f'Handle invalid request to {endpoint.method_name}',
                'type': 'negative',
                'given': ['the API is available'],
                'when': [f'a {endpoint.http_method.value} request is made to "{endpoint.full_path}" with invalid data'],
                'then': ['an error response should be returned'],
                'tags': ['@negative']
            })
        
        return {
            'feature_name': f'{resource_name} API',
            'feature_description': f'As a user I want to interact with {resource_name} resources',
            'tags': [f'@{resource_name.lower()}', '@api'],
            'background': ['Given the application is running', 'And the database is available'],
            'scenarios': scenarios
        }
    
    def _extract_business_domain(self, controller: ControllerClass, endpoints: List[SpringEndpoint]) -> str:
        """Extract business domain information from controller and endpoints"""
        
        # Analyze controller name and endpoint names
        controller_words = re.findall(r'[A-Z][a-z]*', controller.name)
        endpoint_words = []
        
        for endpoint in endpoints:
            method_words = re.findall(r'[A-Z][a-z]*', endpoint.method_name)
            endpoint_words.extend(method_words)
        
        # Common business domains
        domains = {
            'user': 'User Management',
            'customer': 'Customer Management', 
            'order': 'Order Processing',
            'product': 'Product Catalog',
            'payment': 'Payment Processing',
            'inventory': 'Inventory Management',
            'notification': 'Notification System',
            'auth': 'Authentication',
            'report': 'Reporting System'
        }
        
        all_words = [word.lower() for word in controller_words + endpoint_words]
        
        for keyword, domain in domains.items():
            if keyword in all_words:
                return domain
        
        return 'Business API'
    
    def _extract_feature_from_text(self, text: str) -> Dict:
        """Extract feature information from plain text when JSON parsing fails"""
        
        # This is a simplified extraction - in a real implementation,
        # you'd have more sophisticated text parsing
        
        feature_name_match = re.search(r'Feature:\s*(.+)', text, re.IGNORECASE)
        feature_name = feature_name_match.group(1) if feature_name_match else "API Feature"
        
        scenarios = []
        scenario_matches = re.findall(r'Scenario:\s*(.+?)(?=Scenario:|$)', text, re.DOTALL | re.IGNORECASE)
        
        for scenario_text in scenario_matches:
            given_steps = re.findall(r'Given\s+(.+)', scenario_text)
            when_steps = re.findall(r'When\s+(.+)', scenario_text)
            then_steps = re.findall(r'Then\s+(.+)', scenario_text)
            
            if given_steps or when_steps or then_steps:
                scenarios.append({
                    'name': scenario_text.split('\n')[0].strip(),
                    'type': 'positive',
                    'given': given_steps,
                    'when': when_steps,
                    'then': then_steps,
                    'tags': []
                })
        
        return {
            'feature_name': feature_name,
            'feature_description': f'Testing {feature_name}',
            'tags': ['@api'],
            'background': [],
            'scenarios': scenarios
        }
    
    def write_feature_files(self, features: List[GherkinFeature], output_dir: str) -> List[str]:
        """Write Gherkin features to .feature files"""
        
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        written_files = []
        
        for feature in features:
            filename = f"{feature.feature_name.lower().replace(' ', '_')}.feature"
            file_path = output_path / filename
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(self._format_gherkin_feature(feature))
            
            written_files.append(str(file_path))
            print(f"   ✅ Written feature file: {filename}")
        
        return written_files
    
    def _format_gherkin_feature(self, feature: GherkinFeature) -> str:
        """Format GherkinFeature as proper Gherkin syntax"""
        
        lines = []
        
        # Add tags
        if feature.tags:
            lines.append(' '.join(feature.tags))
        
        # Add feature header
        lines.append(f"Feature: {feature.feature_name}")
        lines.append(f"  {feature.feature_description}")
        lines.append("")
        
        # Add background if present
        if feature.background:
            lines.append("  Background:")
            for step in feature.background:
                lines.append(f"    {step}")
            lines.append("")
        
        # Add scenarios
        for scenario in feature.scenarios:
            # Add scenario tags
            if scenario.tags:
                lines.append(f"  {' '.join(scenario.tags)}")
            
            # Add scenario header
            if scenario.examples:
                lines.append(f"  Scenario Outline: {scenario.name}")
            else:
                lines.append(f"  Scenario: {scenario.name}")
            
            # Add Given steps
            for i, step in enumerate(scenario.given_steps):
                keyword = "Given" if i == 0 else "And"
                lines.append(f"    {keyword} {step}")
            
            # Add When steps
            for i, step in enumerate(scenario.when_steps):
                keyword = "When" if i == 0 else "And"
                lines.append(f"    {keyword} {step}")
            
            # Add Then steps
            for i, step in enumerate(scenario.then_steps):
                keyword = "Then" if i == 0 else "And"
                lines.append(f"    {keyword} {step}")
            
            # Add examples if present
            if scenario.examples:
                lines.append("")
                lines.append("    Examples:")
                
                if scenario.examples:
                    # Extract keys from first example
                    keys = list(scenario.examples[0].keys())
                    header = "      | " + " | ".join(keys) + " |"
                    lines.append(header)
                    
                    for example in scenario.examples:
                        values = [str(example.get(key, '')) for key in keys]
                        row = "      | " + " | ".join(values) + " |"
                        lines.append(row)
            
            lines.append("")
        
        return '\n'.join(lines)


if __name__ == "__main__":
    # Example usage
    from knowledge_store import KnowledgeStore
    
    store = KnowledgeStore()
    generator = GherkinFeatureGenerator("your-openai-api-key", store)
    
    print("Gherkin Feature Generator initialized")
    print("Use generate_features_for_project() to create feature files")