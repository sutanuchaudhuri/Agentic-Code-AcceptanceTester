"""
Cucumber Test Framework Setup
Creates complete Cucumber test infrastructure with runners and step definitions
"""

import os
import re
from pathlib import Path
from typing import Dict, List, Set, Optional
from dataclasses import dataclass

from gherkin_generator import GherkinFeature, GherkinScenario
from enhanced_spring_scanner import ControllerClass, ModelClass
from knowledge_store import KnowledgeStore


@dataclass
class StepDefinition:
    """Represents a Cucumber step definition method"""
    annotation: str  # @Given, @When, @Then
    pattern: str
    method_name: str
    parameters: List[str]
    implementation: str


@dataclass
class TestFrameworkConfig:
    """Configuration for test framework setup"""
    base_package: str
    test_base_url: str
    runner_class_name: str
    step_definitions_package: str
    features_path: str
    reports_path: str


class CucumberFrameworkSetup:
    """Sets up complete Cucumber test framework with AI-generated implementations"""
    
    def __init__(self, openai_api_key: str, knowledge_store: KnowledgeStore):
        self.openai_api_key = openai_api_key
        self.knowledge_store = knowledge_store
        
        # Common step patterns that can be reused
        self.common_step_patterns = {
            'api_available': r'the API is available',
            'authentication': r'valid authentication (?:credentials )?(?:are )?provided',
            'request_made': r'a (GET|POST|PUT|DELETE|PATCH) request is made to "([^"]*)"(?: with (.*))?',
            'response_status': r'the response status should be (\d+)',
            'response_contains': r'the response should contain (.*)',
            'validation_error': r'(?:validation )?errors? should be returned',
            'data_created': r'(?:the )?(?:created )?(?:resource|data) should be (?:returned|created)',
            'database_state': r'the (?:database|system) (?:is|should be) (.*)',
            'user_role': r'(?:the user|I) (?:am|have) (?:a |an )?([^\s]+)(?: role| permissions)?',
            'test_data': r'(?:the following|test) data (?:is available|exists)?:?'
        }
    
    def setup_test_framework(self, project_path: str, features: List[GherkinFeature],
                           controllers: List[ControllerClass], models: List[ModelClass],
                           output_dir: str) -> Dict:
        """Setup complete Cucumber test framework"""
        
        print("🥒 Setting up Cucumber test framework...")
        
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Create test project structure
        test_structure = self._create_test_project_structure(output_path)
        print(f"   📁 Created test project structure")
        
        # Generate configuration
        config = self._generate_test_config(project_path, controllers)
        
        # Generate Cucumber runner
        runner_code = self._generate_cucumber_runner(config, features)
        runner_path = test_structure['src_test_java'] / 'CucumberTestRunner.java'
        with open(runner_path, 'w', encoding='utf-8') as f:
            f.write(runner_code)
        print(f"   🏃 Generated Cucumber runner")
        
        # Extract all unique steps from features
        all_steps = self._extract_all_steps(features)
        print(f"   📝 Extracted {len(all_steps)} unique steps")
        
        # Generate step definitions
        step_definition_files = self._generate_step_definitions(
            all_steps, features, controllers, models, config, test_structure['src_test_java']
        )
        print(f"   🔧 Generated {len(step_definition_files)} step definition files")
        
        # Generate utility classes
        utility_files = self._generate_utility_classes(
            config, controllers, models, test_structure['src_test_java']
        )
        print(f"   🔨 Generated {len(utility_files)} utility classes")
        
        # Generate test configuration
        config_files = self._generate_test_configuration(
            config, test_structure['src_test_resources']
        )
        print(f"   ⚙️ Generated {len(config_files)} configuration files")
        
        # Generate enhanced pom.xml with Cucumber dependencies
        pom_path = self._generate_cucumber_pom(output_path, config)
        print(f"   📦 Generated pom.xml with Cucumber dependencies")
        
        return {
            'success': True,
            'output_directory': str(output_path),
            'test_structure': test_structure,
            'runner_file': str(runner_path),
            'step_definition_files': step_definition_files,
            'utility_files': utility_files,
            'config_files': config_files,
            'pom_file': str(pom_path),
            'total_steps': len(all_steps),
            'features_count': len(features)
        }
    
    def _create_test_project_structure(self, output_path: Path) -> Dict[str, Path]:
        """Create standard Maven test project structure"""
        
        structure = {
            'src_main_java': output_path / 'src' / 'main' / 'java',
            'src_test_java': output_path / 'src' / 'test' / 'java',
            'src_test_resources': output_path / 'src' / 'test' / 'resources',
            'features': output_path / 'src' / 'test' / 'resources' / 'features',
            'test_data': output_path / 'src' / 'test' / 'resources' / 'test-data',
            'reports': output_path / 'target' / 'cucumber-reports'
        }
        
        for path in structure.values():
            path.mkdir(parents=True, exist_ok=True)
        
        return structure
    
    def _generate_test_config(self, project_path: str, controllers: List[ControllerClass]) -> TestFrameworkConfig:
        """Generate test configuration"""
        
        # Extract base package from controllers
        base_packages = set()
        for controller in controllers:
            if controller.package:
                parts = controller.package.split('.')
                if len(parts) >= 2:
                    base_packages.add('.'.join(parts[:2]))
        
        base_package = list(base_packages)[0] if base_packages else 'com.example'
        
        return TestFrameworkConfig(
            base_package=base_package,
            test_base_url='http://localhost:8080',
            runner_class_name='CucumberTestRunner',
            step_definitions_package=f'{base_package}.test.stepdefinitions',
            features_path='classpath:features',
            reports_path='target/cucumber-reports'
        )
    
    def _generate_cucumber_runner(self, config: TestFrameworkConfig, features: List[GherkinFeature]) -> str:
        """Generate Cucumber test runner class"""
        
        # Extract unique tags from features
        all_tags = set()
        for feature in features:
            all_tags.update(feature.tags)
            for scenario in feature.scenarios:
                all_tags.update(scenario.tags or [])
        
        # Clean tags (remove @ prefix)
        clean_tags = [tag.lstrip('@') for tag in all_tags if tag.startswith('@')]
        
        runner_code = f'''package {config.step_definitions_package};

import io.cucumber.junit.Cucumber;
import io.cucumber.junit.CucumberOptions;
import org.junit.runner.RunWith;

/**
 * Cucumber Test Runner
 * Configures and executes all Cucumber feature files
 * 
 * Generated automatically by Acceptance Test Generator
 */
@RunWith(Cucumber.class)
@CucumberOptions(
    features = "{config.features_path}",
    glue = {{"{config.step_definitions_package}"}},
    plugin = {{
        "pretty",
        "html:{config.reports_path}/html-report",
        "json:{config.reports_path}/cucumber-report.json",
        "junit:{config.reports_path}/cucumber-report.xml",
        "timeline:{config.reports_path}/timeline"
    }},
    tags = "not @ignore",
    monochrome = true,
    publish = true
)
public class {config.runner_class_name} {{
    // This class remains empty - Cucumber uses annotations to configure test execution
}}
'''
        
        return runner_code
    
    def _extract_all_steps(self, features: List[GherkinFeature]) -> Set[str]:
        """Extract all unique steps from all features"""
        
        all_steps = set()
        
        for feature in features:
            # Background steps
            all_steps.update(feature.background)
            
            # Scenario steps
            for scenario in feature.scenarios:
                all_steps.update(scenario.given_steps)
                all_steps.update(scenario.when_steps)
                all_steps.update(scenario.then_steps)
        
        return all_steps
    
    def _generate_step_definitions(self, all_steps: Set[str], features: List[GherkinFeature],
                                 controllers: List[ControllerClass], models: List[ModelClass],
                                 config: TestFrameworkConfig, output_dir: Path) -> List[str]:
        """Generate step definition files organized by feature/controller"""
        
        generated_files = []
        
        # Group steps by feature/controller
        step_groups = self._group_steps_by_feature(all_steps, features)
        
        for group_name, steps in step_groups.items():
            step_definitions = self._generate_step_definitions_for_group(
                group_name, steps, controllers, models, config
            )
            
            if step_definitions:
                class_name = f"{group_name.title()}StepDefinitions"
                file_content = self._create_step_definition_class(
                    class_name, step_definitions, config
                )
                
                file_path = output_dir / f"{class_name}.java"
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(file_content)
                
                generated_files.append(str(file_path))
                print(f"     ✅ Generated {class_name}.java with {len(step_definitions)} steps")
        
        # Generate common steps file
        common_steps = self._generate_common_step_definitions(config)
        common_file_path = output_dir / "CommonStepDefinitions.java"
        with open(common_file_path, 'w', encoding='utf-8') as f:
            f.write(common_steps)
        generated_files.append(str(common_file_path))
        
        return generated_files
    
    def _group_steps_by_feature(self, all_steps: Set[str], features: List[GherkinFeature]) -> Dict[str, List[str]]:
        """Group steps by feature for organized step definition files"""
        
        groups = {}
        
        for feature in features:
            feature_steps = set()
            
            # Collect all steps for this feature
            feature_steps.update(feature.background)
            for scenario in feature.scenarios:
                feature_steps.update(scenario.given_steps)
                feature_steps.update(scenario.when_steps)
                feature_steps.update(scenario.then_steps)
            
            # Use feature name as group key
            group_name = feature.feature_name.lower().replace(' ', '_')
            if group_name not in groups:
                groups[group_name] = []
            
            groups[group_name].extend(list(feature_steps))
        
        # Remove duplicates
        for group_name in groups:
            groups[group_name] = list(set(groups[group_name]))
        
        return groups
    
    def _generate_step_definitions_for_group(self, group_name: str, steps: List[str],
                                           controllers: List[ControllerClass],
                                           models: List[ModelClass],
                                           config: TestFrameworkConfig) -> List[StepDefinition]:
        """Generate step definitions for a group of steps using AI"""
        
        step_definitions = []
        
        for step in steps:
            if not step.strip():
                continue
            
            step_def = self._generate_ai_step_definition(step, group_name, controllers, models, config)
            if step_def:
                step_definitions.append(step_def)
        
        return step_definitions
    
    def _generate_ai_step_definition(self, step: str, group_name: str,
                                   controllers: List[ControllerClass],
                                   models: List[ModelClass],
                                   config: TestFrameworkConfig) -> Optional[StepDefinition]:
        """Generate a single step definition using AI"""
        
        # Check cache first
        cache_key = f"step_def_{step}_{group_name}"
        cached_result = self.knowledge_store.get_ai_analysis(cache_key, "step_definition")
        
        if cached_result:
            return self._parse_cached_step_definition(cached_result['analysis'])
        
        # Determine step type
        step_type = self._determine_step_type(step)
        
        # Generate using AI
        try:
            import openai
            openai.api_key = self.openai_api_key
            
            prompt = self._create_step_definition_prompt(step, step_type, group_name, controllers, models, config)
            
            response = openai.ChatCompletion.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": self._get_step_definition_system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=1500,
                temperature=0.3
            )
            
            implementation = response.choices[0].message.content
            
            # Parse the AI response
            step_def = self._parse_ai_step_implementation(step, step_type, implementation)
            
            # Cache the result
            if step_def:
                self.knowledge_store.store_ai_analysis(
                    cache_key, "step_definition", {'step': step}, step_def.__dict__, 0.9
                )
            
            return step_def
            
        except Exception as e:
            print(f"     ⚠️ AI step generation failed for '{step}': {e}")
            return self._generate_fallback_step_definition(step, step_type)
    
    def _create_step_definition_prompt(self, step: str, step_type: str, group_name: str,
                                     controllers: List[ControllerClass],
                                     models: List[ModelClass],
                                     config: TestFrameworkConfig) -> str:
        """Create prompt for AI step definition generation"""
        
        # Find relevant controllers and models for this step
        relevant_controllers = self._find_relevant_controllers(step, controllers)
        relevant_models = self._find_relevant_models(step, models)
        
        prompt = f"""Generate a complete Cucumber step definition implementation for this step:

**Step**: "{step}"
**Step Type**: {step_type}
**Feature Group**: {group_name}
**Base URL**: {config.test_base_url}

**Relevant Controllers:**
"""
        
        for controller in relevant_controllers:
            prompt += f"- {controller.name} (base path: {controller.base_path})\n"
            for endpoint in controller.endpoints[:3]:  # Limit to first 3 endpoints
                prompt += f"  - {endpoint.http_method.value} {endpoint.full_path}\n"
        
        prompt += f"""

**Relevant Models:**
"""
        for model in relevant_models:
            prompt += f"- {model.name}: {[f['name'] + ':' + f['type'] for f in model.fields[:5]]}\n"
        
        prompt += f"""

**Requirements:**
1. Generate a complete Java method implementation
2. Use appropriate Cucumber annotations (@Given, @When, @Then)
3. Include proper regex pattern for parameter extraction
4. Implement realistic HTTP calls using RestTemplate or similar
5. Include proper assertions and error handling
6. Use realistic test data
7. Handle authentication if required
8. Include proper logging for debugging

**Context Variables Available:**
- RestTemplate restTemplate (for HTTP calls)
- String baseUrl = "{config.test_base_url}"
- Map<String, Object> testContext (for storing data between steps)
- ObjectMapper objectMapper (for JSON handling)

**Response Format:**
Provide the complete method implementation with:
1. Annotation with regex pattern
2. Method signature with parameters
3. Complete method body with implementation
4. Proper error handling and assertions

Example format:
```java
@Given("^the API is available$")
public void theApiIsAvailable() {{
    // Implementation here
}}
```

Generate production-ready code that would actually work in a real test environment."""
        
        return prompt
    
    def _get_step_definition_system_prompt(self) -> str:
        """Get system prompt for step definition generation"""
        return """You are an expert test automation engineer specializing in Cucumber/BDD testing for Spring Boot applications.

Your expertise includes:
- Writing robust Cucumber step definitions
- REST API testing with proper HTTP calls
- Test data management and realistic test scenarios
- Error handling and assertion best practices
- Spring Boot testing patterns and conventions
- Authentication and security testing

Generate step definitions that:
- Are immediately executable without modification
- Include proper error handling and logging
- Use realistic test data and scenarios
- Follow testing best practices
- Are maintainable and readable
- Handle edge cases appropriately

Focus on creating production-ready test code that would catch real bugs."""
    
    def _determine_step_type(self, step: str) -> str:
        """Determine the type of Gherkin step"""
        step_lower = step.lower().strip()
        
        if step_lower.startswith('given') or step_lower.startswith('and given'):
            return 'given'
        elif step_lower.startswith('when') or step_lower.startswith('and when'):
            return 'when'
        elif step_lower.startswith('then') or step_lower.startswith('and then'):
            return 'then'
        elif step_lower.startswith('and') or step_lower.startswith('but'):
            return 'and'
        else:
            # Analyze step content to determine type
            if any(keyword in step_lower for keyword in ['available', 'exists', 'configured', 'authenticated']):
                return 'given'
            elif any(keyword in step_lower for keyword in ['request', 'call', 'send', 'submit']):
                return 'when'
            elif any(keyword in step_lower for keyword in ['should', 'response', 'status', 'contain']):
                return 'then'
            else:
                return 'given'  # Default
    
    def _find_relevant_controllers(self, step: str, controllers: List[ControllerClass]) -> List[ControllerClass]:
        """Find controllers relevant to the step"""
        relevant = []
        step_lower = step.lower()
        
        for controller in controllers:
            # Check if controller name appears in step
            controller_words = re.findall(r'[A-Z][a-z]*', controller.name)
            if any(word.lower() in step_lower for word in controller_words):
                relevant.append(controller)
                continue
            
            # Check if any endpoint paths appear in step
            for endpoint in controller.endpoints:
                path_parts = endpoint.full_path.split('/')
                if any(part.lower() in step_lower for part in path_parts if part and not part.startswith('{')):
                    relevant.append(controller)
                    break
        
        return relevant[:3]  # Limit to most relevant
    
    def _find_relevant_models(self, step: str, models: List[ModelClass]) -> List[ModelClass]:
        """Find models relevant to the step"""
        relevant = []
        step_lower = step.lower()
        
        for model in models:
            if model.name.lower() in step_lower:
                relevant.append(model)
        
        return relevant[:3]  # Limit to most relevant
    
    def _parse_ai_step_implementation(self, step: str, step_type: str, implementation: str) -> Optional[StepDefinition]:
        """Parse AI-generated step implementation"""
        
        # Extract annotation pattern
        annotation_match = re.search(r'@(Given|When|Then|And)\s*\(\s*"([^"]+)"\s*\)', implementation)
        if not annotation_match:
            return None
        
        annotation = annotation_match.group(1)
        pattern = annotation_match.group(2)
        
        # Extract method name
        method_match = re.search(r'public\s+void\s+(\w+)\s*\([^)]*\)', implementation)
        method_name = method_match.group(1) if method_match else self._generate_method_name(step)
        
        # Extract parameters
        param_match = re.search(r'public\s+void\s+\w+\s*\(([^)]*)\)', implementation)
        parameters = []
        if param_match and param_match.group(1).strip():
            param_string = param_match.group(1)
            # Parse parameters (simplified)
            param_parts = param_string.split(',')
            for part in param_parts:
                part = part.strip()
                if ' ' in part:
                    param_name = part.split()[-1]
                    parameters.append(param_name)
        
        # Clean the implementation
        clean_implementation = self._clean_implementation(implementation)
        
        return StepDefinition(
            annotation=f'@{annotation}',
            pattern=pattern,
            method_name=method_name,
            parameters=parameters,
            implementation=clean_implementation
        )
    
    def _generate_fallback_step_definition(self, step: str, step_type: str) -> StepDefinition:
        """Generate fallback step definition when AI fails"""
        
        method_name = self._generate_method_name(step)
        pattern = self._generate_pattern_from_step(step)
        annotation = f'@{step_type.title()}'
        
        # Simple fallback implementation
        implementation = f'''    {annotation}("^{pattern}$")
    public void {method_name}() {{
        // TODO: Implement step: {step}
        log.info("Executing step: {step}");
        // Add implementation here
    }}'''
        
        return StepDefinition(
            annotation=annotation,
            pattern=pattern,
            method_name=method_name,
            parameters=[],
            implementation=implementation
        )
    
    def _generate_method_name(self, step: str) -> str:
        """Generate method name from step text"""
        # Remove common words and convert to camelCase
        words = re.findall(r'\w+', step.lower())
        
        # Remove common Gherkin words
        common_words = {'given', 'when', 'then', 'and', 'but', 'the', 'a', 'an', 'is', 'are', 'should', 'be'}
        meaningful_words = [word for word in words if word not in common_words]
        
        if not meaningful_words:
            meaningful_words = words
        
        # Limit to reasonable length
        meaningful_words = meaningful_words[:5]
        
        # Convert to camelCase
        if meaningful_words:
            method_name = meaningful_words[0] + ''.join(word.title() for word in meaningful_words[1:])
        else:
            method_name = "generatedStep"
        
        return method_name
    
    def _generate_pattern_from_step(self, step: str) -> str:
        """Generate regex pattern from step text"""
        # Simple pattern generation - escape special regex characters
        pattern = re.escape(step)
        
        # Replace common parameter patterns
        pattern = re.sub(r'\\\"[^\\\"]*\\\"', '"([^"]*)"', pattern)  # Quoted strings
        pattern = re.sub(r'\\d+', '(\\\\d+)', pattern)  # Numbers
        
        return pattern
    
    def _clean_implementation(self, implementation: str) -> str:
        """Clean and format the implementation code"""
        
        # Remove code block markers
        implementation = re.sub(r'```java', '', implementation)
        implementation = re.sub(r'```', '', implementation)
        
        # Ensure proper indentation
        lines = implementation.split('\n')
        cleaned_lines = []
        
        for line in lines:
            if line.strip():
                # Ensure minimum indentation for method content
                if not line.startswith('    ') and not line.startswith('@') and not line.startswith('public'):
                    line = '    ' + line.lstrip()
                cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)
    
    def _create_step_definition_class(self, class_name: str, step_definitions: List[StepDefinition],
                                    config: TestFrameworkConfig) -> str:
        """Create complete step definition class"""
        
        imports = '''package {package};

import io.cucumber.java.en.Given;
import io.cucumber.java.en.When;
import io.cucumber.java.en.Then;
import io.cucumber.java.en.And;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.*;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.*;

/**
 * Step definitions for {class_name}
 * Generated automatically by Acceptance Test Generator
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@TestPropertySource(properties = {{"spring.profiles.active=test"}})
public class {class_name} {{

    private static final Logger log = LoggerFactory.getLogger({class_name}.class);
    
    @Autowired
    private TestRestTemplate restTemplate;
    
    @Autowired
    private ObjectMapper objectMapper;
    
    private String baseUrl = "{base_url}";
    private Map<String, Object> testContext = new HashMap<>();
    private ResponseEntity<String> lastResponse;

'''.format(
            package=config.step_definitions_package,
            class_name=class_name,
            base_url=config.test_base_url
        )
        
        # Add step definition methods
        methods = []
        for step_def in step_definitions:
            methods.append(step_def.implementation)
        
        methods_code = '\n\n'.join(methods)
        
        return imports + methods_code + '\n}\n'
    
    def _generate_common_step_definitions(self, config: TestFrameworkConfig) -> str:
        """Generate common step definitions used across features"""
        
        return f'''package {config.step_definitions_package};

import io.cucumber.java.en.Given;
import io.cucumber.java.en.When;
import io.cucumber.java.en.Then;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.*;

import static org.junit.jupiter.api.Assertions.*;

/**
 * Common step definitions used across all features
 * Generated automatically by Acceptance Test Generator
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
public class CommonStepDefinitions {{

    private static final Logger log = LoggerFactory.getLogger(CommonStepDefinitions.class);
    
    @Autowired
    private TestRestTemplate restTemplate;
    
    @Autowired
    private ObjectMapper objectMapper;
    
    private String baseUrl = "{config.test_base_url}";
    private Map<String, Object> testContext = new HashMap<>();
    private ResponseEntity<String> lastResponse;

    @Given("^the API is available$")
    public void theApiIsAvailable() {{
        log.info("Verifying API availability");
        ResponseEntity<String> response = restTemplate.getForEntity(baseUrl + "/health", String.class);
        // Most Spring Boot apps have actuator health endpoint
        // If not available, just verify the app is running
        if (response.getStatusCode() != HttpStatus.OK) {{
            // Try root endpoint
            response = restTemplate.getForEntity(baseUrl + "/", String.class);
        }}
        assertTrue(response.getStatusCode().is2xxSuccessful() || 
                  response.getStatusCode() == HttpStatus.NOT_FOUND, 
                  "API should be available");
    }}

    @Given("^valid authentication (?:credentials )?(?:are )?provided$")
    public void validAuthenticationIsProvided() {{
        log.info("Setting up valid authentication");
        // TODO: Implement authentication setup based on your security configuration
        // This might involve JWT tokens, Basic auth, OAuth, etc.
        testContext.put("authHeaders", createAuthHeaders());
    }}

    @When("^a (GET|POST|PUT|DELETE|PATCH) request is made to \"([^\"]*)\")$")
    public void aRequestIsMadeTo(String method, String endpoint) {{
        log.info("Making {{}} request to {{}}", method, endpoint);
        
        HttpHeaders headers = (HttpHeaders) testContext.getOrDefault("authHeaders", new HttpHeaders());
        HttpEntity<String> entity = new HttpEntity<>(headers);
        
        String url = baseUrl + endpoint;
        
        try {{
            switch (method.toUpperCase()) {{
                case "GET":
                    lastResponse = restTemplate.exchange(url, HttpMethod.GET, entity, String.class);
                    break;
                case "POST":
                    lastResponse = restTemplate.exchange(url, HttpMethod.POST, entity, String.class);
                    break;
                case "PUT":
                    lastResponse = restTemplate.exchange(url, HttpMethod.PUT, entity, String.class);
                    break;
                case "DELETE":
                    lastResponse = restTemplate.exchange(url, HttpMethod.DELETE, entity, String.class);
                    break;
                case "PATCH":
                    lastResponse = restTemplate.exchange(url, HttpMethod.PATCH, entity, String.class);
                    break;
                default:
                    throw new IllegalArgumentException("Unsupported HTTP method: " + method);
            }}
            
            testContext.put("lastResponse", lastResponse);
            log.info("Response status: {{}}", lastResponse.getStatusCode());
            
        }} catch (Exception e) {{
            log.error("Request failed: {{}}", e.getMessage());
            testContext.put("lastError", e);
        }}
    }}

    @Then("^the response status should be (\\\\d+)$")
    public void theResponseStatusShouldBe(int expectedStatus) {{
        assertNotNull(lastResponse, "No response received");
        assertEquals(expectedStatus, lastResponse.getStatusCodeValue(),
                "Expected status " + expectedStatus + " but got " + lastResponse.getStatusCodeValue());
        log.info("Response status validated: {{}}", expectedStatus);
    }}

    @Then("^the response should contain (.*)$")
    public void theResponseShouldContain(String expectedContent) {{
        assertNotNull(lastResponse, "No response received");
        assertNotNull(lastResponse.getBody(), "Response body is null");
        
        String responseBody = lastResponse.getBody();
        assertTrue(responseBody.contains(expectedContent.replaceAll("^\\"|\\"$", "")),
                "Response should contain: " + expectedContent);
        log.info("Response content validated");
    }}

    @Then("^(?:validation )?errors? should be returned$")
    public void errorsShouldBeReturned() {{
        assertNotNull(lastResponse, "No response received");
        assertTrue(lastResponse.getStatusCode().is4xxClientError(),
                "Expected client error status but got: " + lastResponse.getStatusCode());
        log.info("Error response validated");
    }}

    @Then("^(?:the )?(?:created )?(?:resource|data) should be (?:returned|created)$")
    public void resourceShouldBeCreatedOrReturned() {{
        assertNotNull(lastResponse, "No response received");
        assertTrue(lastResponse.getStatusCode().is2xxSuccessful(),
                "Expected successful status but got: " + lastResponse.getStatusCode());
        
        if (lastResponse.getStatusCode() == HttpStatus.CREATED) {{
            log.info("Resource created successfully");
        }} else {{
            log.info("Resource returned successfully");
        }}
    }}

    private HttpHeaders createAuthHeaders() {{
        HttpHeaders headers = new HttpHeaders();
        // TODO: Add actual authentication headers based on your security setup
        // Examples:
        // headers.setBearerAuth("your-jwt-token");
        // headers.setBasicAuth("username", "password");
        // headers.set("X-API-Key", "your-api-key");
        return headers;
    }}
}}
'''
    
    def _generate_utility_classes(self, config: TestFrameworkConfig, 
                                controllers: List[ControllerClass],
                                models: List[ModelClass], 
                                output_dir: Path) -> List[str]:
        """Generate utility classes for testing"""
        
        utility_files = []
        
        # Generate test data factory
        test_data_factory = self._generate_test_data_factory(models, config)
        factory_path = output_dir / "TestDataFactory.java"
        with open(factory_path, 'w', encoding='utf-8') as f:
            f.write(test_data_factory)
        utility_files.append(str(factory_path))
        
        # Generate API client helper
        api_client = self._generate_api_client_helper(controllers, config)
        client_path = output_dir / "ApiClientHelper.java"
        with open(client_path, 'w', encoding='utf-8') as f:
            f.write(api_client)
        utility_files.append(str(client_path))
        
        return utility_files
    
    def _generate_test_data_factory(self, models: List[ModelClass], config: TestFrameworkConfig) -> str:
        """Generate test data factory class"""
        
        return f'''package {config.step_definitions_package};

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Component;

import java.util.*;
import java.time.LocalDateTime;
import java.time.LocalDate;

/**
 * Factory for generating test data
 * Generated automatically by Acceptance Test Generator
 */
@Component
public class TestDataFactory {{

    private final ObjectMapper objectMapper;
    private final Random random;

    public TestDataFactory(ObjectMapper objectMapper) {{
        this.objectMapper = objectMapper;
        this.random = new Random();
    }}

    /**
     * Generate valid test data for any model type
     */
    public <T> T createValidTestData(Class<T> clazz) {{
        // TODO: Implement specific test data generation based on model classes
        // This would analyze the model fields and generate appropriate test data
        return null;
    }}

    /**
     * Generate invalid test data for validation testing
     */
    public Map<String, Object> createInvalidTestData(String modelName) {{
        Map<String, Object> invalidData = new HashMap<>();
        
        // Add common invalid data patterns
        invalidData.put("id", -1);
        invalidData.put("name", ""); // Empty string
        invalidData.put("email", "invalid-email"); // Invalid email format
        invalidData.put("age", -5); // Negative age
        
        return invalidData;
    }}

    /**
     * Generate random string of specified length
     */
    public String randomString(int length) {{
        String chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < length; i++) {{
            sb.append(chars.charAt(random.nextInt(chars.length())));
        }}
        return sb.toString();
    }}

    /**
     * Generate random email address
     */
    public String randomEmail() {{
        return randomString(8) + "@" + randomString(6) + ".com";
    }}

    /**
     * Generate random phone number
     */
    public String randomPhoneNumber() {{
        return String.format("+1-%03d-%03d-%04d", 
                random.nextInt(900) + 100,
                random.nextInt(900) + 100,
                random.nextInt(9000) + 1000);
    }}
}}
'''
    
    def _generate_api_client_helper(self, controllers: List[ControllerClass], config: TestFrameworkConfig) -> str:
        """Generate API client helper class"""
        
        return f'''package {config.step_definitions_package};

import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.*;
import org.springframework.stereotype.Component;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.Map;

/**
 * Helper class for making API calls in tests
 * Generated automatically by Acceptance Test Generator
 */
@Component
public class ApiClientHelper {{

    private final TestRestTemplate restTemplate;
    private final ObjectMapper objectMapper;
    private final String baseUrl;

    public ApiClientHelper(TestRestTemplate restTemplate, ObjectMapper objectMapper) {{
        this.restTemplate = restTemplate;
        this.objectMapper = objectMapper;
        this.baseUrl = "{config.test_base_url}";
    }}

    /**
     * Make GET request with authentication
     */
    public ResponseEntity<String> get(String endpoint, HttpHeaders headers) {{
        HttpEntity<String> entity = new HttpEntity<>(headers);
        return restTemplate.exchange(baseUrl + endpoint, HttpMethod.GET, entity, String.class);
    }}

    /**
     * Make POST request with JSON body
     */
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

    /**
     * Make PUT request with JSON body
     */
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

    /**
     * Make DELETE request
     */
    public ResponseEntity<String> delete(String endpoint, HttpHeaders headers) {{
        HttpEntity<String> entity = new HttpEntity<>(headers);
        return restTemplate.exchange(baseUrl + endpoint, HttpMethod.DELETE, entity, String.class);
    }}

    /**
     * Create authentication headers
     */
    public HttpHeaders createAuthHeaders(String token) {{
        HttpHeaders headers = new HttpHeaders();
        if (token != null && !token.isEmpty()) {{
            headers.setBearerAuth(token);
        }}
        return headers;
    }}

    /**
     * Parse JSON response to Map
     */
    public Map<String, Object> parseResponse(String jsonResponse) {{
        try {{
            return objectMapper.readValue(jsonResponse, Map.class);
        }} catch (Exception e) {{
            throw new RuntimeException("Failed to parse JSON response", e);
        }}
    }}
}}
'''
    
    def _generate_test_configuration(self, config: TestFrameworkConfig, resources_dir: Path) -> List[str]:
        """Generate test configuration files"""
        
        config_files = []
        
        # Generate application-test.properties
        test_props = f'''# Test configuration
spring.profiles.active=test
server.port=0

# Test database configuration
spring.datasource.url=jdbc:h2:mem:testdb
spring.datasource.driver-class-name=org.h2.Driver
spring.datasource.username=sa
spring.datasource.password=

# JPA configuration for tests
spring.jpa.hibernate.ddl-auto=create-drop
spring.jpa.show-sql=true
spring.jpa.properties.hibernate.format_sql=true

# Logging configuration for tests
logging.level.{config.base_package}=DEBUG
logging.level.org.springframework.web=DEBUG
logging.level.org.hibernate.SQL=DEBUG

# Disable security for tests (if applicable)
# spring.autoconfigure.exclude=org.springframework.boot.autoconfigure.security.servlet.SecurityAutoConfiguration

# Test-specific settings
test.base-url={config.test_base_url}
'''
        
        props_path = resources_dir / "application-test.properties"
        with open(props_path, 'w', encoding='utf-8') as f:
            f.write(test_props)
        config_files.append(str(props_path))
        
        # Generate logback-test.xml
        logback_config = '''<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <appender name="STDOUT" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{HH:mm:ss.SSS} [%thread] %-5level %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <logger name="org.springframework" level="INFO"/>
    <logger name="org.hibernate" level="INFO"/>
    <logger name="io.cucumber" level="INFO"/>
    
    <root level="INFO">
        <appender-ref ref="STDOUT"/>
    </root>
</configuration>
'''
        
        logback_path = resources_dir / "logback-test.xml"
        with open(logback_path, 'w', encoding='utf-8') as f:
            f.write(logback_config)
        config_files.append(str(logback_path))
        
        return config_files
    
    def _generate_cucumber_pom(self, output_dir: Path, config: TestFrameworkConfig) -> str:
        """Generate pom.xml with Cucumber dependencies"""
        
        pom_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 
         http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>{config.base_package}</groupId>
    <artifactId>acceptance-tests</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>Acceptance Tests</name>
    <description>Generated Cucumber acceptance tests</description>

    <properties>
        <maven.compiler.source>11</maven.compiler.source>
        <maven.compiler.target>11</maven.compiler.target>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        
        <spring.boot.version>2.7.0</spring.boot.version>
        <cucumber.version>7.11.0</cucumber.version>
        <junit.version>5.8.2</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-dependencies</artifactId>
                <version>${{spring.boot.version}}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <!-- Spring Boot Test Dependencies -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
            <scope>test</scope>
        </dependency>

        <!-- Cucumber Dependencies -->
        <dependency>
            <groupId>io.cucumber</groupId>
            <artifactId>cucumber-java</artifactId>
            <version>${{cucumber.version}}</version>
            <scope>test</scope>
        </dependency>
        
        <dependency>
            <groupId>io.cucumber</groupId>
            <artifactId>cucumber-junit</artifactId>
            <version>${{cucumber.version}}</version>
            <scope>test</scope>
        </dependency>
        
        <dependency>
            <groupId>io.cucumber</groupId>
            <artifactId>cucumber-spring</artifactId>
            <version>${{cucumber.version}}</version>
            <scope>test</scope>
        </dependency>

        <!-- JUnit 5 Dependencies -->
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${{junit.version}}</version>
            <scope>test</scope>
        </dependency>
        
        <dependency>
            <groupId>org.junit.vintage</groupId>
            <artifactId>junit-vintage-engine</artifactId>
            <version>${{junit.version}}</version>
            <scope>test</scope>
        </dependency>

        <!-- Database Dependencies for Testing -->
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <scope>test</scope>
        </dependency>

        <!-- JSON Processing -->
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
        </dependency>

        <!-- Logging -->
        <dependency>
            <groupId>ch.qos.logback</groupId>
            <artifactId>logback-classic</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
                <version>${{spring.boot.version}}</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.0.0-M7</version>
                <configuration>
                    <includes>
                        <include>**/*Test.java</include>
                        <include>**/Test*.java</include>
                        <include>**/CucumberTestRunner.java</include>
                    </includes>
                    <properties>
                        <configurationParameters>
                            junit.jupiter.execution.parallel.enabled=false
                        </configurationParameters>
                    </properties>
                </configuration>
            </plugin>

            <plugin>
                <groupId>net.masterthought</groupId>
                <artifactId>maven-cucumber-reporting</artifactId>
                <version>5.7.0</version>
                <executions>
                    <execution>
                        <id>execution</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>generate</goal>
                        </goals>
                        <configuration>
                            <projectName>Acceptance Tests</projectName>
                            <outputDirectory>${{project.build.directory}}/cucumber-report-html</outputDirectory>
                            <inputDirectory>${{project.build.directory}}/cucumber-reports</inputDirectory>
                            <jsonFiles>
                                <param>**/*.json</param>
                            </jsonFiles>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
'''
        
        pom_path = output_dir / "pom.xml"
        with open(pom_path, 'w', encoding='utf-8') as f:
            f.write(pom_content)
        
        return str(pom_path)
    
    def _parse_cached_step_definition(self, cached_data: Dict) -> Optional[StepDefinition]:
        """Parse cached step definition data"""
        try:
            return StepDefinition(
                annotation=cached_data.get('annotation', '@Given'),
                pattern=cached_data.get('pattern', ''),
                method_name=cached_data.get('method_name', 'cachedStep'),
                parameters=cached_data.get('parameters', []),
                implementation=cached_data.get('implementation', '')
            )
        except Exception:
            return None


if __name__ == "__main__":
    # Example usage
    from knowledge_store import KnowledgeStore
    
    store = KnowledgeStore()
    framework = CucumberFrameworkSetup("your-openai-api-key", store)
    
    print("Cucumber Framework Setup initialized")
    print("Use setup_test_framework() to create complete test infrastructure")