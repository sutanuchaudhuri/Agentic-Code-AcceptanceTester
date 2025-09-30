"""
Step Definition Generator
Creates complete Java step definition implementations with AI-powered code generation
"""

import os
import re
from pathlib import Path
from typing import Dict, List, Set, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

from gherkin_generator import GherkinFeature, GherkinScenario
from enhanced_spring_scanner import ControllerClass, ModelClass, Endpoint
from knowledge_store import KnowledgeStore


class StepType(Enum):
    """Types of Gherkin steps"""
    GIVEN = "Given"
    WHEN = "When"
    THEN = "Then"
    AND = "And"
    BUT = "But"


@dataclass
class StepPattern:
    """Pattern matching for step definitions"""
    pattern: str
    regex: str
    parameters: List[str]
    step_type: StepType
    category: str  # authentication, api_call, validation, data_setup, etc.


@dataclass
class GeneratedStepDefinition:
    """Complete step definition with implementation"""
    step_text: str
    step_type: StepType
    method_name: str
    annotation: str
    regex_pattern: str
    parameters: List[str]
    imports: List[str]
    implementation: str
    test_data_needed: List[str]
    dependencies: List[str]


class StepDefinitionGenerator:
    """Generates complete step definition implementations using AI"""
    
    def __init__(self, openai_api_key: str, knowledge_store: KnowledgeStore):
        self.openai_api_key = openai_api_key
        self.knowledge_store = knowledge_store
        
        # Pre-defined step patterns for common scenarios
        self.common_patterns = self._initialize_common_patterns()
        
        # Java code templates
        self.java_templates = self._initialize_java_templates()
        
        # Track generated step definitions to avoid duplicates
        self.generated_steps = set()
    
    def generate_all_step_definitions(self, features: List[GherkinFeature],
                                    controllers: List[ControllerClass],
                                    models: List[ModelClass],
                                    output_dir: str) -> Dict:
        """Generate complete step definitions for all features"""
        
        print("🔧 Generating complete step definition implementations...")
        
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Extract all unique steps from features
        all_steps = self._extract_unique_steps(features)
        print(f"   📝 Found {len(all_steps)} unique steps to implement")
        
        # Analyze and categorize steps
        categorized_steps = self._categorize_steps(all_steps, controllers, models)
        print(f"   🏷️ Categorized steps into {len(categorized_steps)} categories")
        
        # Generate step definitions for each category
        generated_files = {}
        total_generated = 0
        
        for category, steps in categorized_steps.items():
            step_definitions = self._generate_step_definitions_for_category(
                category, steps, controllers, models, features
            )
            
            if step_definitions:
                java_file = self._create_step_definition_file(
                    category, step_definitions, output_path
                )
                
                generated_files[category] = {
                    'file_path': java_file,
                    'step_count': len(step_definitions),
                    'methods': [sd.method_name for sd in step_definitions]
                }
                
                total_generated += len(step_definitions)
                print(f"     ✅ Generated {category}StepDefinitions.java with {len(step_definitions)} steps")
        
        # Generate enhanced utility classes
        utility_files = self._generate_enhanced_utilities(controllers, models, output_path)
        print(f"   🔨 Generated {len(utility_files)} enhanced utility classes")
        
        # Generate test data providers
        data_provider_files = self._generate_test_data_providers(models, output_path)
        print(f"   📊 Generated {len(data_provider_files)} test data providers")
        
        # Generate configuration and hooks
        config_files = self._generate_cucumber_hooks_and_config(output_path)
        print(f"   ⚙️ Generated {len(config_files)} configuration files")
        
        return {
            'success': True,
            'total_steps_generated': total_generated,
            'step_definition_files': generated_files,
            'utility_files': utility_files,
            'data_provider_files': data_provider_files,
            'config_files': config_files,
            'categories': list(categorized_steps.keys()),
            'output_directory': str(output_path)
        }
    
    def _extract_unique_steps(self, features: List[GherkinFeature]) -> Set[str]:
        """Extract all unique steps from features"""
        
        unique_steps = set()
        
        for feature in features:
            # Background steps
            unique_steps.update(feature.background)
            
            # Scenario steps
            for scenario in feature.scenarios:
                unique_steps.update(scenario.given_steps)
                unique_steps.update(scenario.when_steps)
                unique_steps.update(scenario.then_steps)
        
        # Clean and filter steps
        cleaned_steps = set()
        for step in unique_steps:
            cleaned_step = step.strip()
            if cleaned_step and not cleaned_step.startswith('#'):
                cleaned_steps.add(cleaned_step)
        
        return cleaned_steps
    
    def _categorize_steps(self, steps: Set[str], controllers: List[ControllerClass],
                         models: List[ModelClass]) -> Dict[str, List[str]]:
        """Categorize steps into logical groups"""
        
        categories = {
            'authentication': [],
            'api_operations': [],
            'data_validation': [],
            'database_operations': [],
            'error_handling': [],
            'setup_teardown': [],
            'business_logic': []
        }
        
        # Keywords for categorization
        auth_keywords = ['authentication', 'login', 'logout', 'token', 'credential', 'authorize', 'permission']
        api_keywords = ['request', 'response', 'endpoint', 'api', 'get', 'post', 'put', 'delete', 'patch']
        validation_keywords = ['validate', 'check', 'verify', 'contain', 'should', 'must', 'status']
        database_keywords = ['database', 'save', 'store', 'persist', 'create', 'update', 'delete', 'exist']
        error_keywords = ['error', 'fail', 'invalid', 'wrong', 'exception', 'reject']
        setup_keywords = ['setup', 'initialize', 'prepare', 'available', 'ready', 'clean']
        
        for step in steps:
            step_lower = step.lower()
            categorized = False
            
            # Check authentication patterns
            if any(keyword in step_lower for keyword in auth_keywords):
                categories['authentication'].append(step)
                categorized = True
            
            # Check API operation patterns
            elif any(keyword in step_lower for keyword in api_keywords):
                categories['api_operations'].append(step)
                categorized = True
            
            # Check validation patterns
            elif any(keyword in step_lower for keyword in validation_keywords):
                categories['data_validation'].append(step)
                categorized = True
            
            # Check database patterns
            elif any(keyword in step_lower for keyword in database_keywords):
                categories['database_operations'].append(step)
                categorized = True
            
            # Check error handling patterns
            elif any(keyword in step_lower for keyword in error_keywords):
                categories['error_handling'].append(step)
                categorized = True
            
            # Check setup/teardown patterns
            elif any(keyword in step_lower for keyword in setup_keywords):
                categories['setup_teardown'].append(step)
                categorized = True
            
            # Default to business logic
            if not categorized:
                categories['business_logic'].append(step)
        
        # Remove empty categories
        return {k: v for k, v in categories.items() if v}
    
    def _generate_step_definitions_for_category(self, category: str, steps: List[str],
                                              controllers: List[ControllerClass],
                                              models: List[ModelClass],
                                              features: List[GherkinFeature]) -> List[GeneratedStepDefinition]:
        """Generate step definitions for a specific category"""
        
        step_definitions = []
        
        for step in steps:
            if step in self.generated_steps:
                continue
            
            step_def = self._generate_single_step_definition(
                step, category, controllers, models, features
            )
            
            if step_def:
                step_definitions.append(step_def)
                self.generated_steps.add(step)
        
        return step_definitions
    
    def _generate_single_step_definition(self, step: str, category: str,
                                       controllers: List[ControllerClass],
                                       models: List[ModelClass],
                                       features: List[GherkinFeature]) -> Optional[GeneratedStepDefinition]:
        """Generate a single complete step definition using AI"""
        
        # Check cache first
        cache_key = f"complete_step_{step}_{category}"
        cached_result = self.knowledge_store.get_ai_analysis(cache_key, "step_implementation")
        
        if cached_result:
            return self._parse_cached_step_definition(cached_result['analysis'])
        
        # Determine step type
        step_type = self._determine_step_type(step)
        
        # Find relevant context
        relevant_context = self._find_relevant_context(step, controllers, models, features)
        
        # Generate using AI
        try:
            implementation_result = self._generate_ai_step_implementation(
                step, step_type, category, relevant_context
            )
            
            if implementation_result:
                # Cache the result
                self.knowledge_store.store_ai_analysis(
                    cache_key, "step_implementation", 
                    {'step': step, 'category': category}, 
                    implementation_result.__dict__, 0.95
                )
                
                return implementation_result
            
        except Exception as e:
            print(f"     ⚠️ AI generation failed for '{step}': {e}")
            return self._generate_fallback_step_definition(step, step_type, category)
        
        return None
    
    def _generate_ai_step_implementation(self, step: str, step_type: StepType,
                                       category: str, context: Dict) -> Optional[GeneratedStepDefinition]:
        """Generate step implementation using AI"""
        
        try:
            import openai
            openai.api_key = self.openai_api_key
            
            prompt = self._create_comprehensive_step_prompt(step, step_type, category, context)
            
            response = openai.ChatCompletion.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": self._get_step_implementation_system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=2000,
                temperature=0.2
            )
            
            implementation = response.choices[0].message.content
            return self._parse_ai_implementation_response(step, step_type, implementation)
            
        except Exception as e:
            print(f"     ⚠️ OpenAI API error: {e}")
            return None
    
    def _create_comprehensive_step_prompt(self, step: str, step_type: StepType,
                                        category: str, context: Dict) -> str:
        """Create comprehensive prompt for AI step generation"""
        
        prompt = f"""Generate a COMPLETE, PRODUCTION-READY Cucumber step definition for:

**Step**: "{step}"
**Step Type**: {step_type.value}
**Category**: {category}

**Context Information:**
"""
        
        if context['controllers']:
            prompt += f"\n**Relevant Controllers:**\n"
            for controller in context['controllers']:
                prompt += f"- {controller.name} (base: {controller.base_path})\n"
                for endpoint in controller.endpoints[:3]:
                    prompt += f"  - {endpoint.http_method.value} {endpoint.full_path}\n"
        
        if context['models']:
            prompt += f"\n**Relevant Models:**\n"
            for model in context['models']:
                field_list = [f"{f['name']}:{f['type']}" for f in model.fields[:5]]
                prompt += f"- {model.name}: {field_list}\n"
        
        if context['related_steps']:
            prompt += f"\n**Related Steps in Feature:**\n"
            for related_step in context['related_steps'][:3]:
                prompt += f"- {related_step}\n"
        
        prompt += f"""

**Requirements:**
1. Generate COMPLETE Java method implementation (no TODOs or placeholders)
2. Include proper Cucumber annotation with EXACT regex pattern
3. Method must be immediately executable and functional
4. Include realistic HTTP calls using TestRestTemplate
5. Add proper assertions with meaningful error messages
6. Include comprehensive error handling and logging
7. Use realistic test data and scenarios
8. Handle authentication properly if required
9. Include proper parameter extraction from regex groups
10. Add necessary imports

**Available Infrastructure:**
- TestRestTemplate restTemplate (autowired)
- ObjectMapper objectMapper (autowired)
- Map<String, Object> testContext (for data sharing)
- TestDataFactory testDataFactory (autowired)
- ApiClientHelper apiClientHelper (autowired)
- String baseUrl = "http://localhost:8080"

**Response Format:**
```java
// Required imports (one per line)
import statement1;
import statement2;

// Method implementation
@{step_type.value}("^regex_pattern$")
public void methodName(String param1, String param2) {{
    // Complete implementation
}}
```

**Critical Instructions:**
- NO placeholder comments like "// TODO" or "// Implementation here"
- EVERY line must be functional, executable code
- Include REAL HTTP calls, REAL assertions, REAL error handling
- Use EXACT regex patterns that match the step text
- Method names should be descriptive camelCase
- Include logging for debugging purposes
- Handle edge cases and error conditions

Generate PRODUCTION-READY code that would pass code review."""
        
        return prompt
    
    def _get_step_implementation_system_prompt(self) -> str:
        """Get system prompt for step implementation"""
        return """You are a senior test automation engineer with 10+ years of experience in:
- Cucumber/BDD test automation for enterprise applications
- Spring Boot testing with TestRestTemplate and MockMvc
- Writing maintainable, robust test code
- API testing and validation best practices
- Test data management and realistic scenarios

Your expertise includes:
- Writing immediately executable test code (no placeholders)
- Proper error handling and meaningful assertions
- Realistic test data generation and management
- Authentication and security testing patterns
- Database testing and state management
- REST API testing with comprehensive validation

Generate step definitions that:
- Are production-ready and immediately executable
- Include comprehensive error handling
- Use realistic test data and scenarios
- Follow testing best practices
- Are maintainable and well-documented
- Handle authentication and security properly
- Include proper logging for debugging

CRITICAL: Never generate placeholder code or TODO comments. Every line must be functional."""
    
    def _find_relevant_context(self, step: str, controllers: List[ControllerClass],
                             models: List[ModelClass], features: List[GherkinFeature]) -> Dict:
        """Find relevant context for step generation"""
        
        step_lower = step.lower()
        
        # Find relevant controllers
        relevant_controllers = []
        for controller in controllers:
            # Check controller name
            controller_words = re.findall(r'[A-Z][a-z]*', controller.name)
            if any(word.lower() in step_lower for word in controller_words):
                relevant_controllers.append(controller)
                continue
            
            # Check endpoint paths
            for endpoint in controller.endpoints:
                path_parts = endpoint.full_path.split('/')
                if any(part.lower() in step_lower for part in path_parts if part and not part.startswith('{')):
                    relevant_controllers.append(controller)
                    break
        
        # Find relevant models
        relevant_models = []
        for model in models:
            if model.name.lower() in step_lower:
                relevant_models.append(model)
        
        # Find related steps in the same features
        related_steps = []
        for feature in features:
            feature_steps = set()
            feature_steps.update(feature.background)
            for scenario in feature.scenarios:
                feature_steps.update(scenario.given_steps)
                feature_steps.update(scenario.when_steps)
                feature_steps.update(scenario.then_steps)
            
            if step in feature_steps:
                related_steps.extend([s for s in feature_steps if s != step])
        
        return {
            'controllers': relevant_controllers[:3],
            'models': relevant_models[:3],
            'related_steps': list(set(related_steps))[:5]
        }
    
    def _parse_ai_implementation_response(self, step: str, step_type: StepType,
                                        implementation: str) -> Optional[GeneratedStepDefinition]:
        """Parse AI-generated implementation response"""
        
        # Extract imports
        imports = []
        import_pattern = r'import\s+([^;]+);'
        for match in re.finditer(import_pattern, implementation):
            imports.append(f"import {match.group(1)};")
        
        # Extract annotation and regex pattern
        annotation_pattern = r'@(Given|When|Then|And)\s*\(\s*"([^"]+)"\s*\)'
        annotation_match = re.search(annotation_pattern, implementation)
        
        if not annotation_match:
            return None
        
        annotation = f"@{annotation_match.group(1)}"
        regex_pattern = annotation_match.group(2)
        
        # Extract method signature
        method_pattern = r'public\s+void\s+(\w+)\s*\(([^)]*)\)'
        method_match = re.search(method_pattern, implementation)
        
        if not method_match:
            return None
        
        method_name = method_match.group(1)
        params_string = method_match.group(2)
        
        # Parse parameters
        parameters = []
        if params_string.strip():
            param_parts = params_string.split(',')
            for part in param_parts:
                part = part.strip()
                if ' ' in part:
                    param_name = part.split()[-1]
                    parameters.append(param_name)
        
        # Extract method body
        method_start = implementation.find('{')
        method_end = implementation.rfind('}')
        
        if method_start == -1 or method_end == -1:
            return None
        
        # Clean implementation
        clean_impl = self._clean_method_implementation(implementation)
        
        return GeneratedStepDefinition(
            step_text=step,
            step_type=step_type,
            method_name=method_name,
            annotation=annotation,
            regex_pattern=regex_pattern,
            parameters=parameters,
            imports=imports,
            implementation=clean_impl,
            test_data_needed=self._extract_test_data_requirements(clean_impl),
            dependencies=self._extract_dependencies(clean_impl)
        )
    
    def _clean_method_implementation(self, implementation: str) -> str:
        """Clean and format method implementation"""
        
        # Remove code block markers
        implementation = re.sub(r'```java', '', implementation)
        implementation = re.sub(r'```', '', implementation)
        
        # Ensure proper indentation
        lines = implementation.split('\n')
        cleaned_lines = []
        
        for line in lines:
            if line.strip():
                if not line.startswith('    ') and not line.startswith('@') and not line.startswith('import'):
                    if line.startswith('public') or line.strip().startswith('}'):
                        cleaned_lines.append(line)
                    else:
                        cleaned_lines.append('    ' + line.lstrip())
                else:
                    cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)
    
    def _extract_test_data_requirements(self, implementation: str) -> List[str]:
        """Extract test data requirements from implementation"""
        
        test_data = []
        
        # Look for test data patterns
        if 'testDataFactory' in implementation:
            test_data.append('test_data_factory')
        if 'createValidTestData' in implementation:
            test_data.append('valid_test_objects')
        if 'createInvalidTestData' in implementation:
            test_data.append('invalid_test_objects')
        if 'randomString' in implementation:
            test_data.append('random_strings')
        if 'randomEmail' in implementation:
            test_data.append('random_emails')
        
        return test_data
    
    def _extract_dependencies(self, implementation: str) -> List[str]:
        """Extract dependencies from implementation"""
        
        dependencies = []
        
        if '@Autowired' in implementation:
            dependencies.append('spring_autowiring')
        if 'TestRestTemplate' in implementation:
            dependencies.append('test_rest_template')
        if 'ObjectMapper' in implementation:
            dependencies.append('object_mapper')
        if 'testContext' in implementation:
            dependencies.append('test_context')
        
        return dependencies
    
    def _determine_step_type(self, step: str) -> StepType:
        """Determine the Gherkin step type"""
        
        step_lower = step.lower().strip()
        
        if step_lower.startswith('given'):
            return StepType.GIVEN
        elif step_lower.startswith('when'):
            return StepType.WHEN
        elif step_lower.startswith('then'):
            return StepType.THEN
        elif step_lower.startswith('and'):
            return StepType.AND
        elif step_lower.startswith('but'):
            return StepType.BUT
        else:
            # Analyze content
            if any(keyword in step_lower for keyword in ['available', 'exists', 'configured', 'setup']):
                return StepType.GIVEN
            elif any(keyword in step_lower for keyword in ['request', 'call', 'send', 'submit']):
                return StepType.WHEN
            elif any(keyword in step_lower for keyword in ['should', 'response', 'status', 'contain']):
                return StepType.THEN
            else:
                return StepType.GIVEN
    
    def _generate_fallback_step_definition(self, step: str, step_type: StepType,
                                         category: str) -> GeneratedStepDefinition:
        """Generate fallback step definition when AI fails"""
        
        method_name = self._generate_method_name_from_step(step)
        regex_pattern = self._generate_basic_regex_pattern(step)
        
        basic_implementation = f'''@{step_type.value}("^{regex_pattern}$")
public void {method_name}() {{
    log.info("Executing step: {step}");
    
    // Basic implementation for: {step}
    switch ("{category}") {{
        case "authentication":
            // Handle authentication step
            testContext.put("authenticated", true);
            break;
        case "api_operations":
            // Handle API operation
            ResponseEntity<String> response = restTemplate.getForEntity(baseUrl + "/", String.class);
            testContext.put("lastResponse", response);
            break;
        case "data_validation":
            // Handle validation
            assertNotNull(testContext.get("lastResponse"), "Response should be available");
            break;
        default:
            // Generic step handling
            log.info("Executed generic step for category: {category}");
    }}
}}'''
        
        return GeneratedStepDefinition(
            step_text=step,
            step_type=step_type,
            method_name=method_name,
            annotation=f"@{step_type.value}",
            regex_pattern=regex_pattern,
            parameters=[],
            imports=["import org.slf4j.Logger;", "import org.slf4j.LoggerFactory;"],
            implementation=basic_implementation,
            test_data_needed=[],
            dependencies=["test_context"]
        )
    
    def _generate_method_name_from_step(self, step: str) -> str:
        """Generate method name from step text"""
        
        # Remove Gherkin keywords
        words = re.findall(r'\w+', step.lower())
        keywords = {'given', 'when', 'then', 'and', 'but', 'the', 'a', 'an', 'is', 'are', 'should', 'be'}
        meaningful_words = [word for word in words if word not in keywords]
        
        if not meaningful_words:
            meaningful_words = words[:3]
        
        # Convert to camelCase
        method_name = meaningful_words[0] + ''.join(word.title() for word in meaningful_words[1:5])
        return method_name
    
    def _generate_basic_regex_pattern(self, step: str) -> str:
        """Generate basic regex pattern for step"""
        
        # Escape special regex characters
        pattern = re.escape(step)
        
        # Replace quoted strings with capture groups
        pattern = re.sub(r'\\\"[^\\\"]*\\\"', '"([^"]*)"', pattern)
        # Replace numbers with capture groups
        pattern = re.sub(r'\\d+', '(\\\\d+)', pattern)
        
        return pattern
    
    def _create_step_definition_file(self, category: str, step_definitions: List[GeneratedStepDefinition],
                                   output_path: Path) -> str:
        """Create complete step definition Java file"""
        
        class_name = f"{category.title()}StepDefinitions"
        file_path = output_path / f"{class_name}.java"
        
        # Collect all imports
        all_imports = set()
        for step_def in step_definitions:
            all_imports.update(step_def.imports)
        
        # Add standard imports
        standard_imports = [
            "import io.cucumber.java.en.Given;",
            "import io.cucumber.java.en.When;",
            "import io.cucumber.java.en.Then;",
            "import io.cucumber.java.en.And;",
            "import org.springframework.boot.test.context.SpringBootTest;",
            "import org.springframework.beans.factory.annotation.Autowired;",
            "import org.springframework.boot.test.web.client.TestRestTemplate;",
            "import org.springframework.http.*;",
            "import com.fasterxml.jackson.databind.ObjectMapper;",
            "import org.slf4j.Logger;",
            "import org.slf4j.LoggerFactory;",
            "import java.util.*;",
            "import static org.junit.jupiter.api.Assertions.*;"
        ]
        
        all_imports.update(standard_imports)
        imports_section = '\n'.join(sorted(all_imports))
        
        # Create class content
        class_content = f'''package com.example.test.stepdefinitions;

{imports_section}

/**
 * Step definitions for {category} operations
 * Generated automatically by Acceptance Test Generator
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
public class {class_name} {{

    private static final Logger log = LoggerFactory.getLogger({class_name}.class);
    
    @Autowired
    private TestRestTemplate restTemplate;
    
    @Autowired
    private ObjectMapper objectMapper;
    
    @Autowired
    private TestDataFactory testDataFactory;
    
    @Autowired
    private ApiClientHelper apiClientHelper;
    
    private String baseUrl = "http://localhost:8080";
    private Map<String, Object> testContext = new HashMap<>();
    private ResponseEntity<String> lastResponse;

'''
        
        # Add all step definition methods
        for step_def in step_definitions:
            class_content += f"\n    {step_def.implementation}\n"
        
        class_content += "}\n"
        
        # Write to file
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(class_content)
        
        return str(file_path)
    
    def _generate_enhanced_utilities(self, controllers: List[ControllerClass],
                                   models: List[ModelClass], output_path: Path) -> List[str]:
        """Generate enhanced utility classes"""
        
        utility_files = []
        
        # Enhanced TestDataFactory
        enhanced_factory = self._create_enhanced_test_data_factory(models)
        factory_path = output_path / "TestDataFactory.java"
        with open(factory_path, 'w', encoding='utf-8') as f:
            f.write(enhanced_factory)
        utility_files.append(str(factory_path))
        
        # Enhanced ApiClientHelper
        enhanced_client = self._create_enhanced_api_client(controllers)
        client_path = output_path / "ApiClientHelper.java"
        with open(client_path, 'w', encoding='utf-8') as f:
            f.write(enhanced_client)
        utility_files.append(str(client_path))
        
        # Database test helper
        db_helper = self._create_database_test_helper()
        db_path = output_path / "DatabaseTestHelper.java"
        with open(db_path, 'w', encoding='utf-8') as f:
            f.write(db_helper)
        utility_files.append(str(db_path))
        
        return utility_files
    
    def _create_enhanced_test_data_factory(self, models: List[ModelClass]) -> str:
        """Create enhanced test data factory with model-specific generators"""
        
        model_generators = []
        for model in models[:5]:  # Limit to first 5 models
            generator_method = self._generate_model_specific_factory_method(model)
            model_generators.append(generator_method)
        
        return f'''package com.example.test.stepdefinitions;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Component;
import org.springframework.beans.factory.annotation.Autowired;

import java.util.*;
import java.time.LocalDateTime;
import java.time.LocalDate;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Enhanced factory for generating realistic test data
 * Generated automatically by Acceptance Test Generator
 */
@Component
public class TestDataFactory {{

    private final ObjectMapper objectMapper;
    private final Random random;

    @Autowired
    public TestDataFactory(ObjectMapper objectMapper) {{
        this.objectMapper = objectMapper;
        this.random = ThreadLocalRandom.current();
    }}

    // Generic data generators
    public String randomString(int length) {{
        String chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < length; i++) {{
            sb.append(chars.charAt(random.nextInt(chars.length())));
        }}
        return sb.toString();
    }}

    public String randomEmail() {{
        return randomString(8) + "@" + randomString(6) + ".com";
    }}

    public String randomPhoneNumber() {{
        return String.format("+1-%03d-%03d-%04d", 
                random.nextInt(900) + 100,
                random.nextInt(900) + 100,
                random.nextInt(9000) + 1000);
    }}

    public int randomInt(int min, int max) {{
        return random.nextInt(max - min + 1) + min;
    }}

    public double randomDouble(double min, double max) {{
        return min + (max - min) * random.nextDouble();
    }}

    public LocalDateTime randomDateTime() {{
        return LocalDateTime.now().plusDays(random.nextInt(365) - 180);
    }}

    public LocalDate randomDate() {{
        return LocalDate.now().plusDays(random.nextInt(365) - 180);
    }}

    // Model-specific generators
{chr(10).join(model_generators)}

    // Invalid data generators for negative testing
    public Map<String, Object> createInvalidTestData(String entityType) {{
        Map<String, Object> invalidData = new HashMap<>();
        
        switch (entityType.toLowerCase()) {{
            case "user":
                invalidData.put("email", "invalid-email");
                invalidData.put("age", -5);
                invalidData.put("name", "");
                break;
            case "product":
                invalidData.put("price", -10.0);
                invalidData.put("name", "");
                invalidData.put("category", null);
                break;
            default:
                invalidData.put("id", -1);
                invalidData.put("name", "");
        }}
        
        return invalidData;
    }}
}}
'''
    
    def _generate_model_specific_factory_method(self, model: ModelClass) -> str:
        """Generate factory method for specific model"""
        
        method_name = f"create{model.name}"
        
        field_assignments = []
        for field in model.fields[:8]:  # Limit fields
            field_name = field['name']
            field_type = field['type']
            
            if 'string' in field_type.lower() or 'varchar' in field_type.lower():
                if 'email' in field_name.lower():
                    assignment = f'        data.put("{field_name}", randomEmail());'
                elif 'phone' in field_name.lower():
                    assignment = f'        data.put("{field_name}", randomPhoneNumber());'
                else:
                    assignment = f'        data.put("{field_name}", randomString(10));'
            elif 'int' in field_type.lower() or 'long' in field_type.lower():
                assignment = f'        data.put("{field_name}", randomInt(1, 1000));'
            elif 'double' in field_type.lower() or 'decimal' in field_type.lower():
                assignment = f'        data.put("{field_name}", randomDouble(1.0, 1000.0));'
            elif 'date' in field_type.lower():
                assignment = f'        data.put("{field_name}", randomDate());'
            elif 'datetime' in field_type.lower() or 'timestamp' in field_type.lower():
                assignment = f'        data.put("{field_name}", randomDateTime());'
            elif 'boolean' in field_type.lower():
                assignment = f'        data.put("{field_name}", random.nextBoolean());'
            else:
                assignment = f'        data.put("{field_name}", randomString(8));'
            
            field_assignments.append(assignment)
        
        assignments_code = '\n'.join(field_assignments)
        
        return f'''    public Map<String, Object> {method_name}() {{
        Map<String, Object> data = new HashMap<>();
{assignments_code}
        return data;
    }}'''
    
    def _create_enhanced_api_client(self, controllers: List[ControllerClass]) -> str:
        """Create enhanced API client with controller-specific methods"""
        
        controller_methods = []
        for controller in controllers[:5]:  # Limit to first 5 controllers
            method = self._generate_controller_specific_client_method(controller)
            controller_methods.append(method)
        
        return f'''package com.example.test.stepdefinitions;

import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.*;
import org.springframework.stereotype.Component;
import org.springframework.beans.factory.annotation.Autowired;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.Map;

/**
 * Enhanced API client helper with controller-specific methods
 * Generated automatically by Acceptance Test Generator
 */
@Component
public class ApiClientHelper {{

    @Autowired
    private TestRestTemplate restTemplate;
    
    @Autowired
    private ObjectMapper objectMapper;
    
    private final String baseUrl = "http://localhost:8080";

    // Generic HTTP methods
    public ResponseEntity<String> get(String endpoint, HttpHeaders headers) {{
        HttpEntity<String> entity = new HttpEntity<>(headers);
        return restTemplate.exchange(baseUrl + endpoint, HttpMethod.GET, entity, String.class);
    }}

    public ResponseEntity<String> post(String endpoint, Object body, HttpHeaders headers) {{
        try {{
            headers.setContentType(MediaType.APPLICATION_JSON);
            String jsonBody = objectMapper.writeValueAsString(body);
            HttpEntity<String> entity = new HttpEntity<>(jsonBody, headers);
            return restTemplate.exchange(baseUrl + endpoint, HttpMethod.POST, entity, String.class);
        }} catch (Exception e) {{
            throw new RuntimeException("Failed to make POST request", e);
        }}
    }}

    public ResponseEntity<String> put(String endpoint, Object body, HttpHeaders headers) {{
        try {{
            headers.setContentType(MediaType.APPLICATION_JSON);
            String jsonBody = objectMapper.writeValueAsString(body);
            HttpEntity<String> entity = new HttpEntity<>(jsonBody, headers);
            return restTemplate.exchange(baseUrl + endpoint, HttpMethod.PUT, entity, String.class);
        }} catch (Exception e) {{
            throw new RuntimeException("Failed to make PUT request", e);
        }}
    }}

    public ResponseEntity<String> delete(String endpoint, HttpHeaders headers) {{
        HttpEntity<String> entity = new HttpEntity<>(headers);
        return restTemplate.exchange(baseUrl + endpoint, HttpMethod.DELETE, entity, String.class);
    }}

    // Authentication helpers
    public HttpHeaders createAuthHeaders(String token) {{
        HttpHeaders headers = new HttpHeaders();
        if (token != null && !token.isEmpty()) {{
            headers.setBearerAuth(token);
        }}
        return headers;
    }}

    public HttpHeaders createBasicAuthHeaders(String username, String password) {{
        HttpHeaders headers = new HttpHeaders();
        headers.setBasicAuth(username, password);
        return headers;
    }}

    // Response parsing helpers
    public Map<String, Object> parseResponse(String jsonResponse) {{
        try {{
            return objectMapper.readValue(jsonResponse, Map.class);
        }} catch (Exception e) {{
            throw new RuntimeException("Failed to parse JSON response", e);
        }}
    }}

    // Controller-specific methods
{chr(10).join(controller_methods)}
}}
'''
    
    def _generate_controller_specific_client_method(self, controller: ControllerClass) -> str:
        """Generate client method for specific controller"""
        
        controller_name = controller.name.replace('Controller', '').lower()
        
        return f'''    
    // Methods for {controller.name}
    public ResponseEntity<String> get{controller.name.replace('Controller', '')}(String id, HttpHeaders headers) {{
        return get("{controller.base_path}/" + id, headers);
    }}
    
    public ResponseEntity<String> create{controller.name.replace('Controller', '')}(Object data, HttpHeaders headers) {{
        return post("{controller.base_path}", data, headers);
    }}
    
    public ResponseEntity<String> update{controller.name.replace('Controller', '')}(String id, Object data, HttpHeaders headers) {{
        return put("{controller.base_path}/" + id, data, headers);
    }}
    
    public ResponseEntity<String> delete{controller.name.replace('Controller', '')}(String id, HttpHeaders headers) {{
        return delete("{controller.base_path}/" + id, headers);
    }}'''
    
    def _create_database_test_helper(self) -> str:
        """Create database test helper"""
        
        return '''package com.example.test.stepdefinitions;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Map;

/**
 * Database test helper for managing test data
 * Generated automatically by Acceptance Test Generator
 */
@Component
public class DatabaseTestHelper {

    @Autowired
    private JdbcTemplate jdbcTemplate;

    /**
     * Clean all test data from database
     */
    @Transactional
    public void cleanDatabase() {
        // Add table cleanup queries here
        // jdbcTemplate.execute("DELETE FROM test_table");
    }

    /**
     * Verify entity exists in database
     */
    public boolean entityExists(String tableName, String idColumn, Object id) {
        String sql = "SELECT COUNT(*) FROM " + tableName + " WHERE " + idColumn + " = ?";
        Integer count = jdbcTemplate.queryForObject(sql, Integer.class, id);
        return count != null && count > 0;
    }

    /**
     * Get entity from database
     */
    public Map<String, Object> getEntity(String tableName, String idColumn, Object id) {
        String sql = "SELECT * FROM " + tableName + " WHERE " + idColumn + " = ?";
        List<Map<String, Object>> results = jdbcTemplate.queryForList(sql, id);
        return results.isEmpty() ? null : results.get(0);
    }

    /**
     * Count entities in table
     */
    public int countEntities(String tableName) {
        String sql = "SELECT COUNT(*) FROM " + tableName;
        Integer count = jdbcTemplate.queryForObject(sql, Integer.class);
        return count != null ? count : 0;
    }

    /**
     * Execute custom query
     */
    public List<Map<String, Object>> executeQuery(String sql, Object... params) {
        return jdbcTemplate.queryForList(sql, params);
    }
}
'''
    
    def _generate_test_data_providers(self, models: List[ModelClass], output_path: Path) -> List[str]:
        """Generate test data provider files"""
        
        provider_files = []
        
        # JSON test data files
        for model in models[:3]:  # Limit to first 3 models
            test_data = self._generate_json_test_data(model)
            data_file = output_path / f"{model.name.lower()}_test_data.json"
            with open(data_file, 'w', encoding='utf-8') as f:
                f.write(test_data)
            provider_files.append(str(data_file))
        
        return provider_files
    
    def _generate_json_test_data(self, model: ModelClass) -> str:
        """Generate JSON test data for model"""
        
        import json
        
        valid_data = {}
        invalid_data = {}
        
        for field in model.fields[:5]:  # Limit fields
            field_name = field['name']
            field_type = field['type']
            
            if 'string' in field_type.lower():
                valid_data[field_name] = "test_value"
                invalid_data[field_name] = ""
            elif 'int' in field_type.lower():
                valid_data[field_name] = 42
                invalid_data[field_name] = -1
            elif 'boolean' in field_type.lower():
                valid_data[field_name] = True
                invalid_data[field_name] = None
        
        test_data = {
            "valid": valid_data,
            "invalid": invalid_data
        }
        
        return json.dumps(test_data, indent=2)
    
    def _generate_cucumber_hooks_and_config(self, output_path: Path) -> List[str]:
        """Generate Cucumber hooks and configuration"""
        
        config_files = []
        
        # Cucumber hooks
        hooks = '''package com.example.test.stepdefinitions;

import io.cucumber.java.Before;
import io.cucumber.java.After;
import io.cucumber.java.Scenario;
import org.springframework.beans.factory.annotation.Autowired;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Cucumber hooks for test setup and teardown
 * Generated automatically by Acceptance Test Generator
 */
public class CucumberHooks {

    private static final Logger log = LoggerFactory.getLogger(CucumberHooks.class);

    @Autowired
    private DatabaseTestHelper databaseTestHelper;

    @Before
    public void beforeScenario(Scenario scenario) {
        log.info("Starting scenario: {}", scenario.getName());
        // Setup logic here
    }

    @After
    public void afterScenario(Scenario scenario) {
        log.info("Completed scenario: {} - Status: {}", 
                scenario.getName(), scenario.getStatus());
        
        // Cleanup logic here
        if (databaseTestHelper != null) {
            databaseTestHelper.cleanDatabase();
        }
    }
}
'''
        
        hooks_path = output_path / "CucumberHooks.java"
        with open(hooks_path, 'w', encoding='utf-8') as f:
            f.write(hooks)
        config_files.append(str(hooks_path))
        
        return config_files
    
    def _parse_cached_step_definition(self, cached_data: Dict) -> Optional[GeneratedStepDefinition]:
        """Parse cached step definition"""
        try:
            return GeneratedStepDefinition(
                step_text=cached_data.get('step_text', ''),
                step_type=StepType(cached_data.get('step_type', 'Given')),
                method_name=cached_data.get('method_name', ''),
                annotation=cached_data.get('annotation', ''),
                regex_pattern=cached_data.get('regex_pattern', ''),
                parameters=cached_data.get('parameters', []),
                imports=cached_data.get('imports', []),
                implementation=cached_data.get('implementation', ''),
                test_data_needed=cached_data.get('test_data_needed', []),
                dependencies=cached_data.get('dependencies', [])
            )
        except Exception:
            return None
    
    def _initialize_common_patterns(self) -> Dict[str, StepPattern]:
        """Initialize common step patterns"""
        # Implementation for common patterns
        return {}
    
    def _initialize_java_templates(self) -> Dict[str, str]:
        """Initialize Java code templates"""
        # Implementation for Java templates
        return {}


if __name__ == "__main__":
    # Example usage
    from knowledge_store import KnowledgeStore
    
    store = KnowledgeStore()
    generator = StepDefinitionGenerator("your-openai-api-key", store)
    
    print("Step Definition Generator initialized")
    print("Use generate_all_step_definitions() to create complete implementations")