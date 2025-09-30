"""
Dependency Analysis & Mock Framework Generator
Comprehensive analysis of application contexts and dependencies with intelligent mock generation
"""

import os
import re
import json
from pathlib import Path
from typing import Dict, List, Set, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from enum import Enum
import ast
import sqlite3
from datetime import datetime

# Import our system components
from enhanced_spring_scanner import EnhancedSpringScanner, ControllerClass, ModelClass
from knowledge_store import KnowledgeStore
from java_extractor import JavaFileExtractor


class DependencyType(Enum):
    """Types of dependencies identified in the system"""
    SPRING_COMPONENT = "spring_component"
    DATABASE = "database"
    REST_CLIENT = "rest_client"
    MESSAGE_QUEUE = "message_queue"
    CACHE = "cache"
    EXTERNAL_SERVICE = "external_service"
    FILE_SYSTEM = "file_system"
    SECURITY = "security"
    CONFIGURATION = "configuration"
    TEST_INFRASTRUCTURE = "test_infrastructure"


class MockType(Enum):
    """Types of mocks that can be generated"""
    MOCKITO_MOCK = "mockito_mock"
    SPRING_MOCK_BEAN = "spring_mock_bean"
    WIREMOCK_SERVER = "wiremock_server"
    TESTCONTAINERS = "testcontainers"
    EMBEDDED_DATABASE = "embedded_database"
    MOCK_MVC = "mock_mvc"
    REST_TEMPLATE_MOCK = "rest_template_mock"


@dataclass
class DependencyInfo:
    """Information about a detected dependency"""
    name: str
    type: DependencyType
    class_name: str
    package_name: str
    annotation: Optional[str]
    injection_point: str  # field, constructor, setter
    scope: str  # singleton, prototype, etc.
    configuration_required: bool
    external_endpoints: List[str]
    data_sources: List[str]
    mock_recommendations: List[MockType]


@dataclass
class FieldInfo:
    """Detailed information about a field in a model/entity/bean"""
    name: str
    type: str
    java_type: str
    annotations: List[str]
    is_nullable: bool
    is_primary_key: bool
    is_foreign_key: bool
    default_value: Optional[str]
    constraints: List[str]  # @Size, @NotNull, @Pattern, etc.
    relationship_type: Optional[str]  # OneToMany, ManyToOne, etc.
    relationship_target: Optional[str]  # Target entity class
    validation_rules: List[str]
    mock_strategy: str  # How to generate mock data for this field


@dataclass
class ModelInfo:
    """Comprehensive information about models, entities, beans, and POJOs"""
    name: str
    class_name: str
    package_name: str
    file_path: str
    model_type: str  # Entity, DTO, POJO, Bean, Model, etc.
    annotations: List[str]
    fields: List[FieldInfo]
    constructors: List[Dict[str, Any]]
    methods: List[Dict[str, Any]]
    inheritance: Optional[str]  # Parent class if any
    interfaces: List[str]  # Implemented interfaces
    relationships: List[Dict[str, Any]]  # JPA relationships
    validation_groups: List[str]  # Bean validation groups
    serialization_info: Dict[str, Any]  # Jackson annotations, etc.
    database_info: Dict[str, Any]  # Table name, indexes, etc.
    mock_configuration: Dict[str, Any]  # Mock generation configuration


@dataclass
class ApplicationContext:
    """Spring application context analysis"""
    main_class: str
    package_base: str
    component_scan_packages: List[str]
    configuration_classes: List[str]
    bean_definitions: List[Dict[str, Any]]
    auto_configurations: List[str]
    profiles: List[str]
    properties_files: List[str]


@dataclass
class MockConfiguration:
    """Mock configuration for a specific dependency"""
    dependency_name: str
    mock_type: MockType
    mock_class_name: str
    setup_code: str
    test_data: str
    verification_code: str
    imports_required: List[str]
    annotations_required: List[str]


class DependencyAnalyzer:
    """Comprehensive dependency analysis and mock generation system"""
    
    def __init__(self, openai_api_key: str, knowledge_store: KnowledgeStore):
        self.openai_api_key = openai_api_key
        self.knowledge_store = knowledge_store
        self.java_extractor = JavaFileExtractor("")
        self.scanner = EnhancedSpringScanner(openai_api_key, knowledge_store)
        
        # Initialize dependency patterns
        self._init_dependency_patterns()
        self._init_mock_templates()
        self._init_model_analysis_patterns()
    
    def _init_model_analysis_patterns(self):
        """Initialize patterns for model/entity/bean analysis"""
        self.model_annotations = {
            '@Entity', '@Table', '@Document', '@Embeddable', '@MappedSuperclass',
            '@Component', '@Service', '@Repository', '@Controller', '@RestController',
            '@Configuration', '@Bean', '@Data', '@Entity', '@JsonIgnoreProperties',
            '@JsonPropertyOrder', '@XmlRootElement', '@XmlElement'
        }
        
        self.field_annotations = {
            '@Id', '@GeneratedValue', '@Column', '@JoinColumn', '@OneToMany', '@ManyToOne',
            '@OneToOne', '@ManyToMany', '@Transient', '@Version', '@CreationTimestamp',
            '@UpdateTimestamp', '@NotNull', '@NotEmpty', '@NotBlank', '@Size', '@Min',
            '@Max', '@Pattern', '@Email', '@Valid', '@JsonProperty', '@JsonIgnore',
            '@JsonFormat', '@XmlAttribute', '@XmlElement', '@Enumerated', '@Temporal',
            '@Lob', '@Basic', '@Fetch', '@LazyCollection', '@OrderBy', '@Where'
        }
        
        self.validation_annotations = {
            '@Valid', '@NotNull', '@NotEmpty', '@NotBlank', '@Size', '@Min', '@Max',
            '@DecimalMin', '@DecimalMax', '@Positive', '@PositiveOrZero', '@Negative',
            '@NegativeOrZero', '@Past', '@PastOrPresent', '@Future', '@FutureOrPresent',
            '@Pattern', '@Email', '@AssertTrue', '@AssertFalse', '@Null'
        }
        
        self.jpa_relationship_annotations = {
            '@OneToOne', '@OneToMany', '@ManyToOne', '@ManyToMany', '@JoinTable',
            '@JoinColumn', '@JoinColumns', '@InverseJoinColumn', '@MapsId',
            '@PrimaryKeyJoinColumn', '@AssociationOverride', '@AttributeOverride'
        }
        
        self.serialization_annotations = {
            '@JsonProperty', '@JsonIgnore', '@JsonIgnoreProperties', '@JsonFormat',
            '@JsonInclude', '@JsonPropertyOrder', '@JsonTypeInfo', '@JsonSubTypes',
            '@JsonCreator', '@JsonValue', '@JsonUnwrapped', '@JsonManagedReference',
            '@JsonBackReference', '@JsonIdentityInfo', '@JsonView'
        }
    
    def _init_dependency_patterns(self):
        """Initialize patterns for dependency detection"""
        self.spring_annotations = {
            '@Autowired', '@Inject', '@Resource', '@Value',
            '@Component', '@Service', '@Repository', '@Controller', '@RestController',
            '@Configuration', '@Bean', '@ComponentScan', '@EnableAutoConfiguration',
            '@SpringBootApplication', '@ConditionalOnClass', '@ConditionalOnProperty'
        }
        
        self.database_patterns = {
            'DataSource', 'JdbcTemplate', 'EntityManager', 'SessionFactory',
            'MongoTemplate', 'RedisTemplate', 'CassandraTemplate',
            '@Entity', '@Table', '@Repository', '@Transactional'
        }
        
        self.external_service_patterns = {
            'RestTemplate', 'WebClient', 'FeignClient', 'OpenFeign',
            'HttpClient', 'OkHttpClient', '@FeignClient', '@LoadBalanced'
        }
        
        self.message_queue_patterns = {
            'KafkaTemplate', 'RabbitTemplate', 'JmsTemplate', 'SqsTemplate',
            '@KafkaListener', '@RabbitListener', '@JmsListener', '@EventListener'
        }
        
        self.cache_patterns = {
            'CacheManager', 'RedisTemplate', 'EhCacheManager',
            '@Cacheable', '@CacheEvict', '@CachePut', '@EnableCaching'
        }
        
        self.security_patterns = {
            'AuthenticationManager', 'UserDetailsService', 'SecurityContextHolder',
            '@PreAuthorize', '@PostAuthorize', '@Secured', '@EnableWebSecurity'
        }
    
    def _init_mock_templates(self):
        """Initialize mock code templates"""
        self.mock_templates = {
            MockType.MOCKITO_MOCK: {
                'setup': '@Mock\nprivate {service_class} {service_name};',
                'initialization': 'MockitoAnnotations.openMocks(this);',
                'when_then': 'when({service_name}.{method_name}({params})).thenReturn({return_value});',
                'verify': 'verify({service_name}, times({times})).{method_name}({params});'
            },
            MockType.SPRING_MOCK_BEAN: {
                'setup': '@MockBean\nprivate {service_class} {service_name};',
                'when_then': 'given({service_name}.{method_name}({params})).willReturn({return_value});',
                'verify': 'then({service_name}).should(times({times})).{method_name}({params});'
            },
            MockType.WIREMOCK_SERVER: {
                'setup': '@RegisterExtension\nstatic WireMockExtension wireMock = WireMockExtension.newInstance()\n    .options(wireMockConfig().port(8089))\n    .build();',
                'stub': 'wireMock.stubFor(get(urlEqualTo("{endpoint}"))\n    .willReturn(aResponse()\n        .withStatus(200)\n        .withHeader("Content-Type", "application/json")\n        .withBody("{response_body}")));'
            },
            MockType.TESTCONTAINERS: {
                'setup': '@Testcontainers\nclass {test_class} {\n    @Container\n    static {container_type} {container_name} = new {container_type}("{image}");',
                'datasource_config': '@DynamicPropertySource\nstatic void configureProperties(DynamicPropertyRegistry registry) {\n    registry.add("spring.datasource.url", {container_name}::getJdbcUrl);\n}'
            }
        }
    
    def analyze_project_dependencies(self, project_path: str) -> Dict[str, Any]:
        """
        Perform comprehensive dependency analysis of a Spring Boot project
        
        Args:
            project_path: Path to the Spring Boot project
            
        Returns:
            Dictionary containing complete dependency analysis
        """
        print(f"🔍 Starting comprehensive dependency analysis for: {project_path}")
        
        # Initialize analysis result
        analysis_result = {
            'project_path': project_path,
            'timestamp': datetime.now().isoformat(),
            'application_context': None,
            'dependencies': [],
            'mock_configurations': [],
            'spring_components': [],
            'external_integrations': [],
            'database_dependencies': [],
            'test_infrastructure_needed': [],
            'models_and_entities': [],
            'beans_and_pojos': [],
            'field_analysis': [],
            'relationship_mapping': []
        }
        
        try:
            # Step 1: Analyze application context
            print("📊 Step 1: Analyzing Spring application context...")
            app_context = self._analyze_application_context(project_path)
            analysis_result['application_context'] = asdict(app_context)
            
            # Step 2: Extract all Java files and scan for dependencies
            print("🔍 Step 2: Scanning Java files for dependencies...")
            self.java_extractor.project_path = project_path
            java_files = self.java_extractor.extract_java_files()
            file_contents = self.java_extractor.create_file_content_mapping()
            
            # Step 3: Identify Spring components and dependencies
            print("🌸 Step 3: Identifying Spring components...")
            spring_components = self._identify_spring_components(file_contents)
            analysis_result['spring_components'] = [asdict(comp) for comp in spring_components]
            
            # Step 4: Analyze dependency injection points
            print("💉 Step 4: Analyzing dependency injection points...")
            dependencies = self._analyze_dependencies(file_contents, spring_components)
            analysis_result['dependencies'] = [asdict(dep) for dep in dependencies]
            
            # Step 5: Analyze external integrations
            print("🌐 Step 5: Analyzing external integrations...")
            external_integrations = self._analyze_external_integrations(file_contents)
            analysis_result['external_integrations'] = [asdict(ext) for ext in external_integrations]
            
            # Step 6: Analyze database dependencies
            print("💾 Step 6: Analyzing database dependencies...")
            db_dependencies = self._analyze_database_dependencies(file_contents)
            analysis_result['database_dependencies'] = [asdict(db) for db in db_dependencies]
            
            # Step 7: Comprehensive Model, Entity, Bean, and POJO Analysis
            print("📋 Step 7: Analyzing models, entities, beans, and POJOs...")
            models_analysis = self._analyze_models_entities_beans_pojos(file_contents)
            analysis_result['models_and_entities'] = [asdict(model) for model in models_analysis['entities']]
            analysis_result['beans_and_pojos'] = [asdict(bean) for bean in models_analysis['beans_pojos']]
            analysis_result['field_analysis'] = models_analysis['field_analysis']
            analysis_result['relationship_mapping'] = models_analysis['relationship_mapping']
            
            print(f"   ✅ Found {len(models_analysis['entities'])} entities and models")
            print(f"   ✅ Found {len(models_analysis['beans_pojos'])} beans and POJOs")
            print(f"   ✅ Analyzed {len(models_analysis['field_analysis'])} unique fields")
            print(f"   ✅ Mapped {len(models_analysis['relationship_mapping'])} relationships")
            
            # Step 8: Generate mock configurations
            print("🎭 Step 8: Generating mock configurations...")
            all_data_structures = models_analysis['entities'] + models_analysis['beans_pojos']
            mock_configs = self._generate_mock_configurations(dependencies + external_integrations + db_dependencies)
            model_mock_configs = self._generate_model_mock_configurations(all_data_structures)
            all_mock_configs = mock_configs + model_mock_configs
            analysis_result['mock_configurations'] = [asdict(mock) for mock in all_mock_configs]
            
            # Step 9: Determine test infrastructure needs
            print("🧪 Step 9: Determining test infrastructure needs...")
            test_infrastructure = self._determine_test_infrastructure(dependencies + external_integrations + db_dependencies)
            model_test_infrastructure = self._determine_model_test_infrastructure(all_data_structures)
            analysis_result['test_infrastructure_needed'] = test_infrastructure + model_test_infrastructure
            
            # Step 9: Store analysis in knowledge store
            print("💾 Step 10: Storing comprehensive analysis...")
            self.knowledge_store.store_dependency_analysis(project_path, analysis_result)
            self.knowledge_store.store_model_analysis(project_path, models_analysis)
            
            print(f"✅ Comprehensive analysis completed successfully!")
            print(f"   📊 Found {len(dependencies)} dependencies")
            print(f"   🌸 Found {len(spring_components)} Spring components")
            print(f"   🌐 Found {len(external_integrations)} external integrations")
            print(f"   💾 Found {len(db_dependencies)} database dependencies")
            print(f"   📋 Found {len(all_data_structures)} models/entities/beans/POJOs")
            print(f"   🎭 Generated {len(all_mock_configs)} mock configurations")
            
            return analysis_result
            
        except Exception as e:
            print(f"❌ Error during dependency analysis: {e}")
            analysis_result['error'] = str(e)
            return analysis_result
    
    def _analyze_application_context(self, project_path: str) -> ApplicationContext:
        """Analyze Spring application context configuration"""
        
        project_path = Path(project_path)
        main_class = ""
        package_base = ""
        component_scan_packages = []
        configuration_classes = []
        bean_definitions = []
        auto_configurations = []
        profiles = []
        properties_files = []
        
        # Find main application class
        for java_file in project_path.rglob("*.java"):
            try:
                content = java_file.read_text(encoding='utf-8')
                if '@SpringBootApplication' in content:
                    main_class = java_file.stem
                    # Extract package
                    package_match = re.search(r'package\s+([\w\.]+)\s*;', content)
                    if package_match:
                        package_base = package_match.group(1)
                        # Base component scan package
                        component_scan_packages.append(package_base)
                    
                    # Check for custom component scan
                    component_scan_pattern = r'@ComponentScan\s*\([^)]*basePackages\s*=\s*[{"]([^}"]+)["}]'
                    scan_matches = re.findall(component_scan_pattern, content)
                    component_scan_packages.extend(scan_matches)
                
                # Find configuration classes
                if '@Configuration' in content:
                    class_name_match = re.search(r'public\s+class\s+(\w+)', content)
                    if class_name_match:
                        configuration_classes.append(class_name_match.group(1))
                    
                    # Extract bean definitions
                    bean_pattern = r'@Bean[^}]*?\s+(?:public\s+)?[\w<>\[\]]+\s+(\w+)\s*\([^)]*\)'
                    beans = re.findall(bean_pattern, content)
                    for bean in beans:
                        bean_definitions.append({
                            'name': bean,
                            'class': class_name_match.group(1) if class_name_match else 'Unknown'
                        })
                        
            except Exception as e:
                print(f"Error reading {java_file}: {e}")
        
        # Find properties files
        for prop_file in project_path.rglob("application*.properties"):
            properties_files.append(str(prop_file.relative_to(project_path)))
            
            # Extract profiles from properties files
            try:
                content = prop_file.read_text(encoding='utf-8')
                profile_matches = re.findall(r'spring\.profiles\.active\s*=\s*([^\s]+)', content)
                profiles.extend(profile_matches)
            except Exception:
                pass
        
        for yaml_file in project_path.rglob("application*.yml"):
            properties_files.append(str(yaml_file.relative_to(project_path)))
        
        return ApplicationContext(
            main_class=main_class,
            package_base=package_base,
            component_scan_packages=list(set(component_scan_packages)),
            configuration_classes=configuration_classes,
            bean_definitions=bean_definitions,
            auto_configurations=auto_configurations,
            profiles=list(set(profiles)),
            properties_files=properties_files
        )
    
    def _identify_spring_components(self, file_contents: Dict[str, str]) -> List[DependencyInfo]:
        """Identify Spring components and their injection points"""
        
        components = []
        
        for file_path, content in file_contents.items():
            try:
                # Check for Spring component annotations
                for annotation in self.spring_annotations:
                    if annotation in content:
                        class_name = self._extract_class_name(content)
                        package_name = self._extract_package_name(content)
                        
                        if class_name:
                            # Determine component type
                            dep_type = DependencyType.SPRING_COMPONENT
                            if '@Repository' in content:
                                dep_type = DependencyType.DATABASE
                            elif '@RestController' in content or '@Controller' in content:
                                dep_type = DependencyType.SPRING_COMPONENT
                            elif '@Service' in content:
                                dep_type = DependencyType.SPRING_COMPONENT
                            
                            # Find injection points
                            injection_points = self._find_injection_points(content)
                            
                            component = DependencyInfo(
                                name=class_name.lower(),
                                type=dep_type,
                                class_name=class_name,
                                package_name=package_name,
                                annotation=annotation,
                                injection_point=', '.join(injection_points),
                                scope='singleton',  # Default Spring scope
                                configuration_required=False,
                                external_endpoints=[],
                                data_sources=[],
                                mock_recommendations=self._recommend_mocks_for_component(dep_type, content)
                            )
                            components.append(component)
                            
            except Exception as e:
                print(f"Error analyzing component in {file_path}: {e}")
        
        return components
    
    def _analyze_dependencies(self, file_contents: Dict[str, str], components: List[DependencyInfo]) -> List[DependencyInfo]:
        """Analyze dependency injection points and external dependencies"""
        
        dependencies = []
        
        for file_path, content in file_contents.items():
            try:
                # Find @Autowired fields and methods
                autowired_pattern = r'@Autowired[^;]*?private\s+([\w<>]+)\s+(\w+)\s*;'
                autowired_matches = re.findall(autowired_pattern, content, re.MULTILINE | re.DOTALL)
                
                for type_name, field_name in autowired_matches:
                    dep_type = self._classify_dependency_type(type_name, content)
                    
                    dependency = DependencyInfo(
                        name=field_name,
                        type=dep_type,
                        class_name=type_name,
                        package_name=self._extract_package_name(content),
                        annotation='@Autowired',
                        injection_point='field',
                        scope='singleton',
                        configuration_required=dep_type in [DependencyType.DATABASE, DependencyType.EXTERNAL_SERVICE],
                        external_endpoints=self._extract_external_endpoints(content, type_name),
                        data_sources=self._extract_data_sources(content, type_name),
                        mock_recommendations=self._recommend_mocks_for_dependency(dep_type, type_name)
                    )
                    dependencies.append(dependency)
                
                # Find constructor injection
                constructor_pattern = r'public\s+\w+\s*\([^)]*(@Autowired[^)]*|[\w\s,<>]+)\s*\)'
                constructor_matches = re.findall(constructor_pattern, content)
                
                for constructor_params in constructor_matches:
                    # Parse constructor parameters for dependencies
                    param_pattern = r'(\w+)\s+(\w+)'
                    param_matches = re.findall(param_pattern, constructor_params)
                    
                    for type_name, param_name in param_matches:
                        if type_name not in ['String', 'int', 'long', 'boolean', 'double', 'float']:
                            dep_type = self._classify_dependency_type(type_name, content)
                            
                            dependency = DependencyInfo(
                                name=param_name,
                                type=dep_type,
                                class_name=type_name,
                                package_name=self._extract_package_name(content),
                                annotation='constructor_injection',
                                injection_point='constructor',
                                scope='singleton',
                                configuration_required=dep_type in [DependencyType.DATABASE, DependencyType.EXTERNAL_SERVICE],
                                external_endpoints=self._extract_external_endpoints(content, type_name),
                                data_sources=self._extract_data_sources(content, type_name),
                                mock_recommendations=self._recommend_mocks_for_dependency(dep_type, type_name)
                            )
                            dependencies.append(dependency)
                            
            except Exception as e:
                print(f"Error analyzing dependencies in {file_path}: {e}")
        
        return dependencies
    
    def _analyze_external_integrations(self, file_contents: Dict[str, str]) -> List[DependencyInfo]:
        """Analyze external service integrations"""
        
        external_deps = []
        
        for file_path, content in file_contents.items():
            try:
                # Check for REST clients
                for pattern in self.external_service_patterns:
                    if pattern in content:
                        class_name = self._extract_class_name(content)
                        
                        external_dep = DependencyInfo(
                            name=f"{class_name.lower()}_rest_client",
                            type=DependencyType.REST_CLIENT,
                            class_name=pattern,
                            package_name=self._extract_package_name(content),
                            annotation=pattern if pattern.startswith('@') else None,
                            injection_point='field',
                            scope='singleton',
                            configuration_required=True,
                            external_endpoints=self._extract_rest_endpoints(content),
                            data_sources=[],
                            mock_recommendations=[MockType.WIREMOCK_SERVER, MockType.MOCKITO_MOCK]
                        )
                        external_deps.append(external_dep)
                
                # Check for message queues
                for pattern in self.message_queue_patterns:
                    if pattern in content:
                        class_name = self._extract_class_name(content)
                        
                        external_dep = DependencyInfo(
                            name=f"{class_name.lower()}_mq_client",
                            type=DependencyType.MESSAGE_QUEUE,
                            class_name=pattern,
                            package_name=self._extract_package_name(content),
                            annotation=pattern if pattern.startswith('@') else None,
                            injection_point='field',
                            scope='singleton',
                            configuration_required=True,
                            external_endpoints=[],
                            data_sources=[],
                            mock_recommendations=[MockType.TESTCONTAINERS, MockType.MOCKITO_MOCK]
                        )
                        external_deps.append(external_dep)
                        
            except Exception as e:
                print(f"Error analyzing external integrations in {file_path}: {e}")
        
        return external_deps
    
    def _analyze_database_dependencies(self, file_contents: Dict[str, str]) -> List[DependencyInfo]:
        """Analyze database and persistence dependencies"""
        
        db_deps = []
        
        for file_path, content in file_contents.items():
            try:
                # Check for database patterns
                for pattern in self.database_patterns:
                    if pattern in content:
                        class_name = self._extract_class_name(content)
                        
                        db_dep = DependencyInfo(
                            name=f"{class_name.lower()}_db",
                            type=DependencyType.DATABASE,
                            class_name=pattern,
                            package_name=self._extract_package_name(content),
                            annotation=pattern if pattern.startswith('@') else None,
                            injection_point='field',
                            scope='singleton',
                            configuration_required=True,
                            external_endpoints=[],
                            data_sources=self._extract_database_info(content),
                            mock_recommendations=[MockType.EMBEDDED_DATABASE, MockType.TESTCONTAINERS]
                        )
                        db_deps.append(db_dep)
                        
            except Exception as e:
                print(f"Error analyzing database dependencies in {file_path}: {e}")
        
        return db_deps
    
    def _analyze_models_entities_beans_pojos(self, file_contents: Dict[str, str]) -> Dict[str, Any]:
        """Comprehensive analysis of all models, entities, beans, and POJOs for mocking"""
        
        print("   🔍 Scanning for models, entities, beans, and POJOs...")
        
        entities = []
        beans_pojos = []
        field_analysis = {}
        relationship_mapping = []
        
        for file_path, content in file_contents.items():
            try:
                # Skip test files and non-model files
                if '/test/' in file_path or file_path.endswith('Test.java'):
                    continue
                
                class_info = self._extract_class_info(content, file_path)
                if not class_info:
                    continue
                
                model_info = self._analyze_single_model(class_info, content, file_path)
                if model_info:
                    # Categorize by type
                    if self._is_entity_or_model(model_info):
                        entities.append(model_info)
                    else:
                        beans_pojos.append(model_info)
                    
                    # Collect field analysis
                    for field in model_info.fields:
                        field_key = f"{model_info.class_name}.{field.name}"
                        field_analysis[field_key] = {
                            'type': field.type,
                            'java_type': field.java_type,
                            'annotations': field.annotations,
                            'validation_rules': field.validation_rules,
                            'mock_strategy': field.mock_strategy,
                            'is_relationship': field.relationship_type is not None
                        }
                    
                    # Collect relationships
                    for field in model_info.fields:
                        if field.relationship_type and field.relationship_target:
                            relationship_mapping.append({
                                'source_class': model_info.class_name,
                                'source_field': field.name,
                                'relationship_type': field.relationship_type,
                                'target_class': field.relationship_target,
                                'is_owner': '@JoinColumn' in field.annotations
                            })
                
            except Exception as e:
                print(f"     ⚠️ Error analyzing {file_path}: {e}")
                continue
        
        return {
            'entities': entities,
            'beans_pojos': beans_pojos,
            'field_analysis': field_analysis,
            'relationship_mapping': relationship_mapping
        }
    
    def _extract_class_info(self, content: str, file_path: str) -> Optional[Dict[str, Any]]:
        """Extract basic class information from Java content"""
        
        # Find class declaration
        class_pattern = r'(?:public\s+)?(?:abstract\s+)?class\s+(\w+)(?:\s+extends\s+(\w+))?(?:\s+implements\s+([^{]+))?'
        class_match = re.search(class_pattern, content)
        
        if not class_match:
            return None
        
        class_name = class_match.group(1)
        parent_class = class_match.group(2)
        interfaces = []
        
        if class_match.group(3):
            interfaces = [iface.strip() for iface in class_match.group(3).split(',')]
        
        # Extract package
        package_match = re.search(r'package\s+([\w\.]+)\s*;', content)
        package_name = package_match.group(1) if package_match else ""
        
        # Extract class-level annotations
        class_annotations = self._extract_class_annotations(content, class_name)
        
        return {
            'class_name': class_name,
            'package_name': package_name,
            'parent_class': parent_class,
            'interfaces': interfaces,
            'annotations': class_annotations,
            'file_path': file_path
        }
    
    def _extract_class_annotations(self, content: str, class_name: str) -> List[str]:
        """Extract annotations for a specific class"""
        
        annotations = []
        
        # Find class declaration and preceding annotations
        class_pattern = f'((?:@[^\\n]+\\n\\s*)*)(public\\s+)?(?:abstract\\s+)?class\\s+{class_name}'
        match = re.search(class_pattern, content, re.MULTILINE)
        
        if match:
            annotation_block = match.group(1)
            if annotation_block:
                # Extract individual annotations
                annotation_matches = re.findall(r'@(\w+)(?:\([^)]*\))?', annotation_block)
                annotations = [f'@{ann}' for ann in annotation_matches]
        
        return annotations
    
    def _analyze_single_model(self, class_info: Dict[str, Any], content: str, file_path: str) -> Optional[ModelInfo]:
        """Analyze a single model/entity/bean/POJO in detail"""
        
        try:
            # Determine model type
            model_type = self._determine_model_type(class_info['annotations'], content)
            
            # Skip if not a relevant model type
            if model_type == 'Unknown':
                return None
            
            # Extract fields with detailed analysis
            fields = self._extract_detailed_fields(content, class_info['class_name'])
            
            # Extract constructors
            constructors = self._extract_constructors(content, class_info['class_name'])
            
            # Extract methods (getters/setters and business methods)
            methods = self._extract_methods(content, class_info['class_name'])
            
            # Extract relationships
            relationships = self._extract_jpa_relationships(fields)
            
            # Extract validation groups
            validation_groups = self._extract_validation_groups(content)
            
            # Extract serialization info
            serialization_info = self._extract_serialization_info(class_info['annotations'], fields)
            
            # Extract database info
            database_info = self._extract_database_info(class_info['annotations'], content)
            
            # Generate mock configuration
            mock_configuration = self._generate_model_mock_config(class_info, fields, model_type)
            
            return ModelInfo(
                name=class_info['class_name'].lower(),
                class_name=class_info['class_name'],
                package_name=class_info['package_name'],
                file_path=file_path,
                model_type=model_type,
                annotations=class_info['annotations'],
                fields=fields,
                constructors=constructors,
                methods=methods,
                inheritance=class_info['parent_class'],
                interfaces=class_info['interfaces'],
                relationships=relationships,
                validation_groups=validation_groups,
                serialization_info=serialization_info,
                database_info=database_info,
                mock_configuration=mock_configuration
            )
            
        except Exception as e:
            print(f"     ⚠️ Error analyzing model {class_info['class_name']}: {e}")
            return None
    
    def _determine_model_type(self, annotations: List[str], content: str) -> str:
        """Determine the type of model/entity/bean/POJO"""
        
        annotation_set = set(annotations)
        
        if '@Entity' in annotation_set:
            return 'JPA_Entity'
        elif '@Document' in annotation_set:
            return 'MongoDB_Document'
        elif '@Table' in annotation_set:
            return 'Database_Table'
        elif '@Embeddable' in annotation_set:
            return 'JPA_Embeddable'
        elif '@Component' in annotation_set or '@Service' in annotation_set or '@Repository' in annotation_set:
            return 'Spring_Bean'
        elif '@Configuration' in annotation_set:
            return 'Configuration_Bean'
        elif '@Data' in annotation_set or '@Getter' in annotation_set or '@Setter' in annotation_set:
            return 'Lombok_POJO'
        elif any(ann in content for ann in ['@JsonProperty', '@JsonIgnore', '@XmlRootElement']):
            return 'DTO_POJO'
        elif 'implements Serializable' in content:
            return 'Serializable_POJO'
        else:
            # Check if it has typical POJO structure
            if self._has_pojo_structure(content):
                return 'Plain_POJO'
            return 'Unknown'
    
    def _has_pojo_structure(self, content: str) -> bool:
        """Check if class has typical POJO structure"""
        
        # Look for private fields and public getters/setters
        has_private_fields = bool(re.search(r'private\s+\w+\s+\w+\s*;', content))
        has_getters = bool(re.search(r'public\s+\w+\s+get\w+\s*\(', content))
        has_setters = bool(re.search(r'public\s+void\s+set\w+\s*\(', content))
        
        return has_private_fields and (has_getters or has_setters)
    
    def _extract_detailed_fields(self, content: str, class_name: str) -> List[FieldInfo]:
        """Extract detailed field information with annotations and types"""
        
        fields = []
        
        # Complex pattern to match fields with annotations
        field_pattern = r'((?:@[^\n]+\n\s*)*)(private|protected|public)\s+((?:static\s+)?(?:final\s+)?)([\w<>\[\],\s]+)\s+(\w+)(?:\s*=\s*[^;]+)?;'
        
        for match in re.finditer(field_pattern, content, re.MULTILINE):
            annotation_block = match.group(1)
            visibility = match.group(2)
            modifiers = match.group(3)
            java_type = match.group(4).strip()
            field_name = match.group(5)
            
            # Skip static final constants unless they're relevant
            if 'static' in modifiers and 'final' in modifiers:
                continue
            
            # Extract field annotations
            field_annotations = []
            if annotation_block:
                annotation_matches = re.findall(r'@(\w+)(?:\([^)]*\))?', annotation_block)
                field_annotations = [f'@{ann}' for ann in annotation_matches]
            
            # Analyze field properties
            field_info = self._analyze_field_properties(
                field_name, java_type, field_annotations, annotation_block
            )
            
            fields.append(field_info)
        
        return fields
    
    def _analyze_field_properties(self, field_name: str, java_type: str, 
                                  annotations: List[str], annotation_block: str) -> FieldInfo:
        """Analyze detailed properties of a field"""
        
        # Determine basic type
        simplified_type = self._simplify_java_type(java_type)
        
        # Check nullability
        is_nullable = not any(ann in annotations for ann in ['@NotNull', '@NonNull'])
        
        # Check if primary key
        is_primary_key = '@Id' in annotations
        
        # Check if foreign key
        is_foreign_key = any(ann in annotations for ann in ['@JoinColumn', '@ManyToOne', '@OneToOne'])
        
        # Extract default value if specified
        default_value = self._extract_default_value(annotation_block)
        
        # Extract constraints
        constraints = self._extract_field_constraints(annotations, annotation_block)
        
        # Extract relationship info
        relationship_type = self._extract_relationship_type(annotations)
        relationship_target = self._extract_relationship_target(annotation_block, java_type)
        
        # Extract validation rules
        validation_rules = self._extract_field_validation_rules(annotations, annotation_block)
        
        # Determine mock strategy
        mock_strategy = self._determine_field_mock_strategy(
            simplified_type, annotations, constraints, relationship_type
        )
        
        return FieldInfo(
            name=field_name,
            type=simplified_type,
            java_type=java_type,
            annotations=annotations,
            is_nullable=is_nullable,
            is_primary_key=is_primary_key,
            is_foreign_key=is_foreign_key,
            default_value=default_value,
            constraints=constraints,
            relationship_type=relationship_type,
            relationship_target=relationship_target,
            validation_rules=validation_rules,
            mock_strategy=mock_strategy
        )
    
    def _simplify_java_type(self, java_type: str) -> str:
        """Simplify Java type to basic type for mock generation"""
        
        type_lower = java_type.lower()
        
        if 'string' in type_lower:
            return 'String'
        elif any(t in type_lower for t in ['int', 'integer']):
            return 'Integer'
        elif any(t in type_lower for t in ['long']):
            return 'Long'
        elif any(t in type_lower for t in ['double']):
            return 'Double'
        elif any(t in type_lower for t in ['float']):
            return 'Float'
        elif any(t in type_lower for t in ['boolean']):
            return 'Boolean'
        elif any(t in type_lower for t in ['date', 'localdatetime', 'localdate', 'timestamp']):
            return 'Date'
        elif any(t in type_lower for t in ['bigdecimal']):
            return 'BigDecimal'
        elif any(t in type_lower for t in ['uuid']):
            return 'UUID'
        elif any(t in type_lower for t in ['list', 'set', 'collection']):
            return 'Collection'
        elif any(t in type_lower for t in ['map']):
            return 'Map'
        else:
            return 'Object'
    
    def _extract_default_value(self, annotation_block: str) -> Optional[str]:
        """Extract default value from annotations"""
        
        # Look for @Column(columnDefinition = "default 'value'")
        default_match = re.search(r'default\s+[\'"]([^\'"]+)[\'"]', annotation_block, re.IGNORECASE)
        if default_match:
            return default_match.group(1)
        
        # Look for @Builder.Default or similar
        if '@Builder.Default' in annotation_block or '@Default' in annotation_block:
            return 'builder_default'
        
        return None
    
    def _extract_field_constraints(self, annotations: List[str], annotation_block: str) -> List[str]:
        """Extract validation and constraint annotations"""
        
        constraints = []
        
        for annotation in annotations:
            if annotation in self.validation_annotations:
                constraints.append(annotation)
        
        # Extract constraint parameters
        size_match = re.search(r'@Size\s*\(\s*min\s*=\s*(\d+)(?:\s*,\s*max\s*=\s*(\d+))?\s*\)', annotation_block)
        if size_match:
            min_val = size_match.group(1)
            max_val = size_match.group(2) if size_match.group(2) else 'unlimited'
            constraints.append(f'Size(min={min_val}, max={max_val})')
        
        # Extract pattern constraint
        pattern_match = re.search(r'@Pattern\s*\(\s*regexp\s*=\s*[\'"]([^\'"]+)[\'"]', annotation_block)
        if pattern_match:
            constraints.append(f'Pattern({pattern_match.group(1)})')
        
        return constraints
    
    def _extract_relationship_type(self, annotations: List[str]) -> Optional[str]:
        """Extract JPA relationship type"""
        
        for annotation in annotations:
            if annotation in self.jpa_relationship_annotations:
                return annotation.replace('@', '')
        
        return None
    
    def _extract_relationship_target(self, annotation_block: str, java_type: str) -> Optional[str]:
        """Extract relationship target entity"""
        
        # Try to extract from annotation targetEntity
        target_match = re.search(r'targetEntity\s*=\s*(\w+)\.class', annotation_block)
        if target_match:
            return target_match.group(1)
        
        # Try to extract from generic type
        generic_match = re.search(r'<(\w+)>', java_type)
        if generic_match:
            return generic_match.group(1)
        
        # If it's not a basic type, assume it's the target
        if java_type and not self._is_basic_type(java_type):
            # Extract just the class name
            class_name = java_type.split('<')[0].split('.').pop()
            if class_name not in ['List', 'Set', 'Collection', 'Map']:
                return class_name
        
        return None
    
    def _is_basic_type(self, java_type: str) -> bool:
        """Check if a Java type is a basic/primitive type"""
        
        basic_types = {
            'String', 'Integer', 'int', 'Long', 'long', 'Double', 'double',
            'Float', 'float', 'Boolean', 'boolean', 'Character', 'char',
            'Byte', 'byte', 'Short', 'short', 'BigDecimal', 'UUID'
        }
        
        return java_type in basic_types
    
    def _extract_field_validation_rules(self, annotations: List[str], annotation_block: str) -> List[str]:
        """Extract validation rules for field"""
        
        rules = []
        
        if '@NotNull' in annotations:
            rules.append('required')
        if '@NotEmpty' in annotations:
            rules.append('not_empty')
        if '@NotBlank' in annotations:
            rules.append('not_blank')
        if '@Email' in annotations:
            rules.append('email_format')
        
        # Extract numeric validations
        if '@Min' in annotation_block:
            min_match = re.search(r'@Min\s*\(\s*(\d+)\s*\)', annotation_block)
            if min_match:
                rules.append(f'min_value_{min_match.group(1)}')
        
        if '@Max' in annotation_block:
            max_match = re.search(r'@Max\s*\(\s*(\d+)\s*\)', annotation_block)
            if max_match:
                rules.append(f'max_value_{max_match.group(1)}')
        
        return rules
    
    def _determine_field_mock_strategy(self, field_type: str, annotations: List[str],
                                     constraints: List[str], relationship_type: Optional[str]) -> str:
        """Determine the best mock strategy for a field"""
        
        if relationship_type:
            return 'relationship_mock'
        
        if field_type == 'String':
            if '@Email' in annotations:
                return 'email_generator'
            elif any('Pattern' in constraint for constraint in constraints):
                return 'pattern_generator'
            else:
                return 'random_string'
        elif field_type in ['Integer', 'Long']:
            if any('min_value' in rule or 'max_value' in rule for rule in constraints):
                return 'constrained_number'
            else:
                return 'random_number'
        elif field_type == 'Date':
            return 'date_generator'
        elif field_type == 'UUID':
            return 'uuid_generator'
        elif field_type == 'Boolean':
            return 'random_boolean'
        elif field_type == 'Collection':
            return 'collection_generator'
        elif field_type == 'BigDecimal':
            return 'decimal_generator'
        else:
            return 'object_generator'
    
    def _extract_constructors(self, content: str, class_name: str) -> List[Dict[str, Any]]:
        """Extract constructor information"""
        
        constructors = []
        
        # Pattern for constructors
        constructor_pattern = f'(public|protected|private)\\s+{class_name}\\s*\\(([^)]*)\\)'
        
        for match in re.finditer(constructor_pattern, content):
            visibility = match.group(1)
            parameters = match.group(2)
            
            param_list = []
            if parameters.strip():
                params = parameters.split(',')
                for param in params:
                    param = param.strip()
                    if param:
                        parts = param.split()
                        if len(parts) >= 2:
                            param_type = ' '.join(parts[:-1])
                            param_name = parts[-1]
                            param_list.append({'type': param_type, 'name': param_name})
            
            constructors.append({
                'visibility': visibility,
                'parameters': param_list,
                'parameter_count': len(param_list)
            })
        
        return constructors
    
    def _extract_methods(self, content: str, class_name: str) -> List[Dict[str, Any]]:
        """Extract method information (getters, setters, business methods)"""
        
        methods = []
        
        # Pattern for methods
        method_pattern = r'(public|protected|private)\s+(?:static\s+)?(\w+(?:<[^>]*>)?)\s+(\w+)\s*\(([^)]*)\)'
        
        for match in re.finditer(method_pattern, content):
            visibility = match.group(1)
            return_type = match.group(2)
            method_name = match.group(3)
            parameters = match.group(4)
            
            # Skip constructor methods
            if method_name == class_name:
                continue
            
            # Determine method type
            method_type = 'business'
            if method_name.startswith('get') and not parameters.strip():
                method_type = 'getter'
            elif method_name.startswith('set') and len(parameters.split(',')) == 1:
                method_type = 'setter'
            elif method_name.startswith('is') and not parameters.strip():
                method_type = 'boolean_getter'
            
            methods.append({
                'name': method_name,
                'visibility': visibility,
                'return_type': return_type,
                'method_type': method_type,
                'parameters': parameters
            })
        
        return methods
    
    def _extract_jpa_relationships(self, fields: List[FieldInfo]) -> List[Dict[str, Any]]:
        """Extract JPA relationship information"""
        
        relationships = []
        
        for field in fields:
            if field.relationship_type and field.relationship_target:
                relationships.append({
                    'field_name': field.name,
                    'relationship_type': field.relationship_type,
                    'target_entity': field.relationship_target,
                    'is_owner': field.is_foreign_key,
                    'annotations': field.annotations
                })
        
        return relationships
    
    def _extract_validation_groups(self, content: str) -> List[str]:
        """Extract Bean Validation groups"""
        
        groups = []
        
        # Look for validation group definitions
        group_pattern = r'@Valid\s*\(\s*groups\s*=\s*\{([^}]+)\}'
        matches = re.findall(group_pattern, content)
        
        for match in matches:
            group_names = [g.strip().replace('.class', '') for g in match.split(',')]
            groups.extend(group_names)
        
        return list(set(groups))
    
    def _extract_serialization_info(self, class_annotations: List[str], fields: List[FieldInfo]) -> Dict[str, Any]:
        """Extract serialization information"""
        
        serialization_info = {
            'serializable': False,
            'json_annotations': [],
            'xml_annotations': [],
            'ignored_fields': [],
            'custom_serializers': []
        }
        
        # Check if implements Serializable
        serialization_info['serializable'] = any('Serializable' in ann for ann in class_annotations)
        
        # Collect JSON annotations
        json_annotations = [ann for ann in class_annotations if ann.startswith('@Json')]
        serialization_info['json_annotations'] = json_annotations
        
        # Collect XML annotations
        xml_annotations = [ann for ann in class_annotations if ann.startswith('@Xml')]
        serialization_info['xml_annotations'] = xml_annotations
        
        # Find ignored fields
        ignored_fields = []
        for field in fields:
            if '@JsonIgnore' in field.annotations or '@Transient' in field.annotations:
                ignored_fields.append(field.name)
        serialization_info['ignored_fields'] = ignored_fields
        
        return serialization_info
    
    def _extract_database_info(self, annotations: List[str], content: str) -> Dict[str, Any]:
        """Extract database-related information"""
        
        database_info = {
            'table_name': None,
            'schema': None,
            'indexes': [],
            'constraints': [],
            'is_entity': False
        }
        
        if '@Entity' in annotations:
            database_info['is_entity'] = True
        
        # Extract table name
        table_match = re.search(r'@Table\s*\(\s*name\s*=\s*[\'"]([^\'"]+)[\'"]', content)
        if table_match:
            database_info['table_name'] = table_match.group(1)
        
        # Extract schema
        schema_match = re.search(r'@Table\s*\([^)]*schema\s*=\s*[\'"]([^\'"]+)[\'"]', content)
        if schema_match:
            database_info['schema'] = schema_match.group(1)
        
        # Extract indexes
        index_matches = re.findall(r'@Index\s*\(\s*name\s*=\s*[\'"]([^\'"]+)[\'"]', content)
        database_info['indexes'] = index_matches
        
        return database_info
    
    def _generate_model_mock_config(self, class_info: Dict[str, Any], 
                                   fields: List[FieldInfo], model_type: str) -> Dict[str, Any]:
        """Generate mock configuration for a model"""
        
        return {
            'mock_class_name': f"Mock{class_info['class_name']}",
            'mock_strategies': {field.name: field.mock_strategy for field in fields},
            'required_fields': [field.name for field in fields if 'required' in field.validation_rules],
            'relationship_fields': [field.name for field in fields if field.relationship_type],
            'validation_required': any(field.validation_rules for field in fields),
            'builder_pattern': '@Data' in class_info['annotations'] or '@Builder' in class_info['annotations'],
            'factory_method': f"create{class_info['class_name']}",
            'test_data_variants': ['valid', 'invalid', 'minimal', 'complete']
        }
    
    def _is_entity_or_model(self, model_info: ModelInfo) -> bool:
        """Check if model is an entity or domain model"""
        
        entity_indicators = ['@Entity', '@Document', '@Table', '@Embeddable']
        return any(ann in model_info.annotations for ann in entity_indicators)
    
    def _generate_model_mock_configurations(self, models: List[ModelInfo]) -> List[MockConfiguration]:
        """Generate mock configurations for all models"""
        
        mock_configs = []
        
        for model in models:
            # Generate factory mock
            factory_mock = self._create_model_factory_mock(model)
            if factory_mock:
                mock_configs.append(factory_mock)
            
            # Generate builder mock if applicable
            if model.mock_configuration.get('builder_pattern'):
                builder_mock = self._create_model_builder_mock(model)
                if builder_mock:
                    mock_configs.append(builder_mock)
            
            # Generate relationship mocks
            relationship_mocks = self._create_relationship_mocks(model)
            mock_configs.extend(relationship_mocks)
        
        return mock_configs
    
    def _create_model_factory_mock(self, model: ModelInfo) -> Optional[MockConfiguration]:
        """Create factory mock configuration for a model"""
        
        try:
            setup_code = f"""
@Component
public class {model.mock_configuration['mock_class_name']}Factory {{
    
    private final TestDataFactory testDataFactory;
    private final Random random = new Random();
    
    public {model.mock_configuration['mock_class_name']}Factory(TestDataFactory testDataFactory) {{
        this.testDataFactory = testDataFactory;
    }}
    
    public {model.class_name} {model.mock_configuration['factory_method']}Valid() {{
        return {model.class_name}.builder()
{self._generate_field_assignments(model.fields, 'valid')}
            .build();
    }}
    
    public {model.class_name} {model.mock_configuration['factory_method']}Invalid() {{
        return {model.class_name}.builder()
{self._generate_field_assignments(model.fields, 'invalid')}
            .build();
    }}
    
    public List<{model.class_name}> {model.mock_configuration['factory_method']}List(int count) {{
        return IntStream.range(0, count)
            .mapToObj(i -> {model.mock_configuration['factory_method']}Valid())
            .collect(Collectors.toList());
    }}
}}"""
            
            test_data = f"""
// Test data for {model.class_name}
{model.class_name} valid{model.class_name} = {model.mock_configuration['mock_class_name'].lower()}Factory.{model.mock_configuration['factory_method']}Valid();
{model.class_name} invalid{model.class_name} = {model.mock_configuration['mock_class_name'].lower()}Factory.{model.mock_configuration['factory_method']}Invalid();
List<{model.class_name}> {model.class_name.lower()}List = {model.mock_configuration['mock_class_name'].lower()}Factory.{model.mock_configuration['factory_method']}List(5);
"""
            
            return MockConfiguration(
                dependency_name=model.name,
                mock_type=MockType.MOCKITO_MOCK,
                mock_class_name=model.mock_configuration['mock_class_name'] + 'Factory',
                setup_code=setup_code,
                test_data=test_data,
                verification_code=f'assertNotNull(valid{model.class_name});',
                imports_required=[
                    'org.springframework.stereotype.Component',
                    'java.util.List',
                    'java.util.stream.IntStream',
                    'java.util.stream.Collectors',
                    'java.util.Random'
                ],
                annotations_required=['@Component']
            )
            
        except Exception as e:
            print(f"Error creating factory mock for {model.class_name}: {e}")
            return None
    
    def _generate_field_assignments(self, fields: List[FieldInfo], variant: str) -> str:
        """Generate field assignments for mock data"""
        
        assignments = []
        
        for field in fields:
            if field.relationship_type:
                # Skip relationships in basic factory
                continue
            
            assignment = self._generate_single_field_assignment(field, variant)
            if assignment:
                assignments.append(f"            .{field.name}({assignment})")
        
        return '\n'.join(assignments)
    
    def _generate_single_field_assignment(self, field: FieldInfo, variant: str) -> str:
        """Generate assignment for a single field"""
        
        if variant == 'invalid':
            return self._generate_invalid_field_value(field)
        
        if field.mock_strategy == 'email_generator':
            return 'testDataFactory.randomEmail()'
        elif field.mock_strategy == 'random_string':
            return 'testDataFactory.randomString(10)'
        elif field.mock_strategy == 'random_number':
            return 'testDataFactory.randomInt(1, 1000)'
        elif field.mock_strategy == 'date_generator':
            return 'testDataFactory.randomDate()'
        elif field.mock_strategy == 'uuid_generator':
            return 'UUID.randomUUID()'
        elif field.mock_strategy == 'random_boolean':
            return 'random.nextBoolean()'
        elif field.mock_strategy == 'decimal_generator':
            return 'BigDecimal.valueOf(testDataFactory.randomDouble(1.0, 1000.0))'
        else:
            return f'testDataFactory.random{field.type}()'
    
    def _generate_invalid_field_value(self, field: FieldInfo) -> str:
        """Generate invalid value for field (for negative testing)"""
        
        if 'required' in field.validation_rules:
            return 'null'
        elif field.type == 'String':
            if 'email_format' in field.validation_rules:
                return '"invalid-email"'
            else:
                return '""'
        elif field.type in ['Integer', 'Long']:
            if any('min_value' in rule for rule in field.validation_rules):
                return '-1'
            else:
                return 'null'
        else:
            return 'null'
    
    def _create_model_builder_mock(self, model: ModelInfo) -> Optional[MockConfiguration]:
        """Create builder mock configuration for models with builder pattern"""
        
        if not model.mock_configuration.get('builder_pattern'):
            return None
        
        try:
            builder_code = f"""
public class {model.class_name}TestBuilder {{
    
    private {model.class_name}.{model.class_name}Builder builder;
    
    public static {model.class_name}TestBuilder a{model.class_name}() {{
        return new {model.class_name}TestBuilder();
    }}
    
    public {model.class_name}TestBuilder() {{
        builder = {model.class_name}.builder();
        // Set default values
{self._generate_default_builder_values(model.fields)}
    }}
    
{self._generate_builder_methods(model.fields)}
    
    public {model.class_name} build() {{
        return builder.build();
    }}
}}"""
            
            return MockConfiguration(
                dependency_name=f"{model.name}_builder",
                mock_type=MockType.MOCKITO_MOCK,
                mock_class_name=f"{model.class_name}TestBuilder",
                setup_code=builder_code,
                test_data=f"{model.class_name} test{model.class_name} = {model.class_name}TestBuilder.a{model.class_name}().build();",
                verification_code=f'assertNotNull(test{model.class_name});',
                imports_required=['static org.junit.jupiter.api.Assertions.*'],
                annotations_required=[]
            )
            
        except Exception as e:
            print(f"Error creating builder mock for {model.class_name}: {e}")
            return None
    
    def _generate_default_builder_values(self, fields: List[FieldInfo]) -> str:
        """Generate default values for builder pattern"""
        
        assignments = []
        for field in fields:
            if not field.relationship_type and 'required' in field.validation_rules:
                default_value = self._generate_single_field_assignment(field, 'valid')
                assignments.append(f"        builder.{field.name}({default_value});")
        
        return '\n'.join(assignments)
    
    def _generate_builder_methods(self, fields: List[FieldInfo]) -> str:
        """Generate fluent builder methods"""
        
        methods = []
        for field in fields:
            if not field.relationship_type:
                method = f"""    public {field.java_type.split('<')[0]}TestBuilder with{field.name.title()}({field.java_type} {field.name}) {{
        builder.{field.name}({field.name});
        return this;
    }}"""
                methods.append(method)
        
        return '\n\n'.join(methods)
    
    def _create_relationship_mocks(self, model: ModelInfo) -> List[MockConfiguration]:
        """Create mocks for model relationships"""
        
        relationship_mocks = []
        
        for relationship in model.relationships:
            mock_config = self._create_single_relationship_mock(model, relationship)
            if mock_config:
                relationship_mocks.append(mock_config)
        
        return relationship_mocks
    
    def _create_single_relationship_mock(self, model: ModelInfo, relationship: Dict[str, Any]) -> Optional[MockConfiguration]:
        """Create mock for a single relationship"""
        
        try:
            relationship_code = f"""
@MockBean
private {relationship['target_entity']}Repository {relationship['target_entity'].lower()}Repository;

// Mock relationship for {model.class_name}.{relationship['field_name']}
@BeforeEach
void setup{relationship['target_entity']}Relationship() {{
    {relationship['target_entity']} mock{relationship['target_entity']} = new {relationship['target_entity']}();
    // Set up mock target entity
    
    when({relationship['target_entity'].lower()}Repository.findById(anyLong()))
        .thenReturn(Optional.of(mock{relationship['target_entity']}));
}}"""
            
            return MockConfiguration(
                dependency_name=f"{model.name}_{relationship['field_name']}_relationship",
                mock_type=MockType.SPRING_MOCK_BEAN,
                mock_class_name=f"Mock{relationship['target_entity']}Relationship",
                setup_code=relationship_code,
                test_data=f"// Relationship mock between {model.class_name} and {relationship['target_entity']}",
                verification_code=f"verify({relationship['target_entity'].lower()}Repository).findById(anyLong());",
                imports_required=[
                    'org.springframework.boot.test.mock.mockito.MockBean',
                    'org.mockito.Mockito.*',
                    'java.util.Optional'
                ],
                annotations_required=['@MockBean']
            )
            
        except Exception as e:
            print(f"Error creating relationship mock: {e}")
            return None
    
    def _determine_model_test_infrastructure(self, models: List[ModelInfo]) -> List[str]:
        """Determine test infrastructure needs for models"""
        
        infrastructure = []
        
        has_entities = any(self._is_entity_or_model(model) for model in models)
        has_validation = any(any(field.validation_rules for field in model.fields) for model in models)
        has_relationships = any(model.relationships for model in models)
        has_serialization = any(model.serialization_info.get('json_annotations') for model in models)
        
        if has_entities:
            infrastructure.extend([
                'JPA test slice with @DataJpaTest',
                'TestEntityManager for entity testing',
                'Database test containers for integration tests'
            ])
        
        if has_validation:
            infrastructure.extend([
                'Bean Validation test setup',
                'Validator instance for constraint testing',
                'Custom validation test utilities'
            ])
        
        if has_relationships:
            infrastructure.extend([
                'Relationship testing utilities',
                'Entity graph test helpers',
                'Transaction test management'
            ])
        
        if has_serialization:
            infrastructure.extend([
                'JSON test utilities (@JsonTest)',
                'ObjectMapper test configuration',
                'Serialization round-trip testing'
            ])
        
        # Always include model testing basics
        infrastructure.extend([
            'Model test data factories',
            'POJO testing utilities (equals, hashCode, toString)',
            'Builder pattern test helpers',
            'Mock object generation framework'
        ])
        
        return infrastructure
    
    def _generate_mock_configurations(self, dependencies: List[DependencyInfo]) -> List[MockConfiguration]:
        """Generate mock configurations for all dependencies"""
        
        mock_configs = []
        
        for dependency in dependencies:
            for mock_type in dependency.mock_recommendations:
                mock_config = self._create_mock_configuration(dependency, mock_type)
                if mock_config:
                    mock_configs.append(mock_config)
        
        return mock_configs
    
    def _create_mock_configuration(self, dependency: DependencyInfo, mock_type: MockType) -> Optional[MockConfiguration]:
        """Create specific mock configuration for a dependency"""
        
        try:
            template = self.mock_templates.get(mock_type, {})
            
            if mock_type == MockType.MOCKITO_MOCK:
                setup_code = template['setup'].format(
                    service_class=dependency.class_name,
                    service_name=dependency.name
                )
                
                mock_config = MockConfiguration(
                    dependency_name=dependency.name,
                    mock_type=mock_type,
                    mock_class_name=f"Mock{dependency.class_name}",
                    setup_code=setup_code,
                    test_data=self._generate_test_data(dependency),
                    verification_code=template['verify'].format(
                        service_name=dependency.name,
                        method_name='methodName',
                        params='any()',
                        times=1
                    ),
                    imports_required=[
                        'org.mockito.Mock',
                        'org.mockito.MockitoAnnotations',
                        'org.mockito.Mockito.*'
                    ],
                    annotations_required=['@Mock', '@ExtendWith(MockitoExtension.class)']
                )
                
            elif mock_type == MockType.SPRING_MOCK_BEAN:
                setup_code = template['setup'].format(
                    service_class=dependency.class_name,
                    service_name=dependency.name
                )
                
                mock_config = MockConfiguration(
                    dependency_name=dependency.name,
                    mock_type=mock_type,
                    mock_class_name=f"MockBean{dependency.class_name}",
                    setup_code=setup_code,
                    test_data=self._generate_test_data(dependency),
                    verification_code=template['verify'].format(
                        service_name=dependency.name,
                        method_name='methodName',
                        params='any()',
                        times=1
                    ),
                    imports_required=[
                        'org.springframework.boot.test.mock.mockito.MockBean',
                        'org.springframework.test.context.junit.jupiter.SpringJUnitConfig'
                    ],
                    annotations_required=['@MockBean', '@SpringBootTest']
                )
                
            elif mock_type == MockType.WIREMOCK_SERVER:
                mock_config = MockConfiguration(
                    dependency_name=dependency.name,
                    mock_type=mock_type,
                    mock_class_name=f"WireMock{dependency.class_name}",
                    setup_code=template['setup'],
                    test_data=self._generate_wiremock_stubs(dependency),
                    verification_code='wireMock.verify(getRequestedFor(urlEqualTo("/api/endpoint")));',
                    imports_required=[
                        'com.github.tomakehurst.wiremock.junit5.WireMockExtension',
                        'com.github.tomakehurst.wiremock.core.WireMockConfiguration.*',
                        'com.github.tomakehurst.wiremock.client.WireMock.*'
                    ],
                    annotations_required=['@RegisterExtension']
                )
                
            elif mock_type == MockType.TESTCONTAINERS:
                container_type = self._determine_container_type(dependency)
                mock_config = MockConfiguration(
                    dependency_name=dependency.name,
                    mock_type=mock_type,
                    mock_class_name=f"TestContainer{dependency.class_name}",
                    setup_code=template['setup'].format(
                        test_class=f"Test{dependency.class_name}",
                        container_type=container_type,
                        container_name=f"{dependency.name}Container",
                        image=self._get_container_image(dependency)
                    ),
                    test_data=self._generate_container_test_data(dependency),
                    verification_code='assertTrue(container.isRunning());',
                    imports_required=[
                        'org.testcontainers.junit.jupiter.Container',
                        'org.testcontainers.junit.jupiter.Testcontainers',
                        f'org.testcontainers.containers.{container_type}'
                    ],
                    annotations_required=['@Testcontainers', '@Container']
                )
                
            else:
                return None
            
            return mock_config
            
        except Exception as e:
            print(f"Error creating mock configuration for {dependency.name}: {e}")
            return None
    
    # Helper methods
    
    def _extract_class_name(self, content: str) -> str:
        """Extract class name from Java content"""
        match = re.search(r'public\s+class\s+(\w+)', content)
        return match.group(1) if match else ""
    
    def _extract_package_name(self, content: str) -> str:
        """Extract package name from Java content"""
        match = re.search(r'package\s+([\w\.]+)\s*;', content)
        return match.group(1) if match else ""
    
    def _find_injection_points(self, content: str) -> List[str]:
        """Find dependency injection points in Java content"""
        injection_points = []
        
        if '@Autowired' in content:
            injection_points.append('field_injection')
        
        constructor_pattern = r'public\s+\w+\s*\([^)]*@Autowired'
        if re.search(constructor_pattern, content):
            injection_points.append('constructor_injection')
        
        setter_pattern = r'@Autowired[^}]*?public\s+void\s+set\w+'
        if re.search(setter_pattern, content):
            injection_points.append('setter_injection')
        
        return injection_points
    
    def _classify_dependency_type(self, type_name: str, content: str) -> DependencyType:
        """Classify dependency type based on class name and context"""
        
        type_lower = type_name.lower()
        
        if any(pattern.lower() in type_lower for pattern in self.database_patterns):
            return DependencyType.DATABASE
        elif any(pattern.lower() in type_lower for pattern in self.external_service_patterns):
            return DependencyType.REST_CLIENT
        elif any(pattern.lower() in type_lower for pattern in self.message_queue_patterns):
            return DependencyType.MESSAGE_QUEUE
        elif any(pattern.lower() in type_lower for pattern in self.cache_patterns):
            return DependencyType.CACHE
        elif any(pattern.lower() in type_lower for pattern in self.security_patterns):
            return DependencyType.SECURITY
        else:
            return DependencyType.SPRING_COMPONENT
    
    def _recommend_mocks_for_component(self, dep_type: DependencyType, content: str) -> List[MockType]:
        """Recommend appropriate mock types for a component"""
        
        recommendations = []
        
        if dep_type == DependencyType.DATABASE:
            recommendations = [MockType.EMBEDDED_DATABASE, MockType.TESTCONTAINERS, MockType.MOCKITO_MOCK]
        elif dep_type == DependencyType.REST_CLIENT:
            recommendations = [MockType.WIREMOCK_SERVER, MockType.MOCKITO_MOCK]
        elif dep_type == DependencyType.MESSAGE_QUEUE:
            recommendations = [MockType.TESTCONTAINERS, MockType.MOCKITO_MOCK]
        elif dep_type == DependencyType.CACHE:
            recommendations = [MockType.EMBEDDED_DATABASE, MockType.MOCKITO_MOCK]
        elif dep_type == DependencyType.SECURITY:
            recommendations = [MockType.SPRING_MOCK_BEAN, MockType.MOCKITO_MOCK]
        else:
            recommendations = [MockType.MOCKITO_MOCK, MockType.SPRING_MOCK_BEAN]
        
        return recommendations
    
    def _recommend_mocks_for_dependency(self, dep_type: DependencyType, type_name: str) -> List[MockType]:
        """Recommend appropriate mock types for a dependency"""
        return self._recommend_mocks_for_component(dep_type, "")
    
    def _extract_external_endpoints(self, content: str, type_name: str) -> List[str]:
        """Extract external endpoint URLs from content"""
        endpoints = []
        
        # Look for URL patterns
        url_pattern = r'(?:https?://|@Value\("[^"]*?)([^\s"]+(?:/[^\s"]*)?)'
        matches = re.findall(url_pattern, content)
        endpoints.extend(matches)
        
        return endpoints
    
    def _extract_data_sources(self, content: str, type_name: str) -> List[str]:
        """Extract data source information from content"""
        data_sources = []
        
        # Look for data source configurations
        if 'DataSource' in type_name:
            datasource_pattern = r'spring\.datasource\.url=([^\s]+)'
            matches = re.findall(datasource_pattern, content)
            data_sources.extend(matches)
        
        return data_sources
    
    def _extract_rest_endpoints(self, content: str) -> List[str]:
        """Extract REST endpoint patterns from content"""
        endpoints = []
        
        # Look for URL patterns in RestTemplate or WebClient calls
        url_patterns = [
            r'getForEntity\("([^"]+)"',
            r'postForEntity\("([^"]+)"',
            r'exchange\("([^"]+)"',
            r'\.uri\("([^"]+)"'
        ]
        
        for pattern in url_patterns:
            matches = re.findall(pattern, content)
            endpoints.extend(matches)
        
        return endpoints
    
    def _extract_database_info(self, content: str) -> List[str]:
        """Extract database configuration information"""
        db_info = []
        
        # Look for database URLs and configurations
        db_patterns = [
            r'spring\.datasource\.url=([^\s]+)',
            r'jdbc:([^:]+)://([^/]+)',
            r'@Table\(name\s*=\s*"([^"]+)"'
        ]
        
        for pattern in db_patterns:
            matches = re.findall(pattern, content)
            db_info.extend(matches)
        
        return db_info
    
    def _generate_test_data(self, dependency: DependencyInfo) -> str:
        """Generate test data for a dependency"""
        
        if dependency.type == DependencyType.DATABASE:
            return '''
// Test data for database operations
TestEntity testEntity = TestEntity.builder()
    .id(1L)
    .name("Test Name")
    .email("test@example.com")
    .build();
'''
        elif dependency.type == DependencyType.REST_CLIENT:
            return '''
// Test data for REST client
String mockResponse = "{\\"id\\": 1, \\"name\\": \\"Test\\", \\"status\\": \\"active\\"}";
ResponseEntity<String> mockResponseEntity = new ResponseEntity<>(mockResponse, HttpStatus.OK);
'''
        else:
            return f'// Test data for {dependency.name}\n{dependency.class_name} mock{dependency.class_name} = new {dependency.class_name}();'
    
    def _generate_wiremock_stubs(self, dependency: DependencyInfo) -> str:
        """Generate WireMock stub configurations"""
        
        stubs = []
        for endpoint in dependency.external_endpoints:
            stub = f'''
wireMock.stubFor(get(urlEqualTo("{endpoint}"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{{\\"status\\": \\"success\\", \\"data\\": \\"mock_data\\"}}")));
'''
            stubs.append(stub)
        
        return '\n'.join(stubs) if stubs else '''
wireMock.stubFor(get(urlEqualTo("/api/default"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\\"message\\": \\"success\\"}")));
'''
    
    def _determine_container_type(self, dependency: DependencyInfo) -> str:
        """Determine appropriate TestContainer type for dependency"""
        
        if dependency.type == DependencyType.DATABASE:
            if any('postgres' in ds.lower() for ds in dependency.data_sources):
                return 'PostgreSQLContainer'
            elif any('mysql' in ds.lower() for ds in dependency.data_sources):
                return 'MySQLContainer'
            elif any('mongo' in ds.lower() for ds in dependency.data_sources):
                return 'MongoDBContainer'
            else:
                return 'GenericContainer'
        elif dependency.type == DependencyType.MESSAGE_QUEUE:
            if 'kafka' in dependency.class_name.lower():
                return 'KafkaContainer'
            elif 'rabbit' in dependency.class_name.lower():
                return 'RabbitMQContainer'
            else:
                return 'GenericContainer'
        else:
            return 'GenericContainer'
    
    def _get_container_image(self, dependency: DependencyInfo) -> str:
        """Get appropriate Docker image for TestContainer"""
        
        container_type = self._determine_container_type(dependency)
        
        image_map = {
            'PostgreSQLContainer': 'postgres:13',
            'MySQLContainer': 'mysql:8.0',
            'MongoDBContainer': 'mongo:4.4',
            'KafkaContainer': 'confluentinc/cp-kafka:latest',
            'RabbitMQContainer': 'rabbitmq:3-management',
            'GenericContainer': 'alpine:latest'
        }
        
        return image_map.get(container_type, 'alpine:latest')
    
    def _generate_container_test_data(self, dependency: DependencyInfo) -> str:
        """Generate test data for TestContainer setup"""
        
        if dependency.type == DependencyType.DATABASE:
            return '''
@DynamicPropertySource
static void configureProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", container::getJdbcUrl);
    registry.add("spring.datasource.username", container::getUsername);
    registry.add("spring.datasource.password", container::getPassword);
}
'''
        elif dependency.type == DependencyType.MESSAGE_QUEUE:
            return '''
@DynamicPropertySource
static void configureProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.kafka.bootstrap-servers", container::getBootstrapServers);
}
'''
        else:
            return '''
@DynamicPropertySource
static void configureProperties(DynamicPropertyRegistry registry) {
    registry.add("service.url", () -> "http://" + container.getHost() + ":" + container.getFirstMappedPort());
}
'''
    
    def _determine_test_infrastructure(self, dependencies: List[DependencyInfo]) -> List[str]:
        """Determine test infrastructure needs based on dependencies"""
        
        infrastructure = []
        
        has_database = any(dep.type == DependencyType.DATABASE for dep in dependencies)
        has_rest_client = any(dep.type == DependencyType.REST_CLIENT for dep in dependencies)
        has_message_queue = any(dep.type == DependencyType.MESSAGE_QUEUE for dep in dependencies)
        has_cache = any(dep.type == DependencyType.CACHE for dep in dependencies)
        
        if has_database:
            infrastructure.extend(['TestContainers for database testing', 'Embedded database for unit tests'])
        
        if has_rest_client:
            infrastructure.extend(['WireMock for HTTP mocking', '@MockBean for Spring integration tests'])
        
        if has_message_queue:
            infrastructure.extend(['TestContainers for message queue testing', 'Embedded message broker'])
        
        if has_cache:
            infrastructure.extend(['Embedded Redis for cache testing', 'Cache mock configurations'])
        
        # Always include basic test infrastructure
        infrastructure.extend([
            'Mockito for unit testing',
            'Spring Boot Test for integration testing',
            'JUnit 5 test framework',
            'AssertJ for fluent assertions'
        ])
        
        return list(set(infrastructure))


def main():
    """Example usage of the dependency analyzer"""
    
    # Initialize analyzer
    knowledge_store = KnowledgeStore()
    analyzer = DependencyAnalyzer("test-api-key", knowledge_store)
    
    # Analyze a project
    project_path = "/path/to/spring-boot-project"
    analysis = analyzer.analyze_project_dependencies(project_path)
    
    print(f"Analysis completed for {project_path}")
    print(f"Found {len(analysis['dependencies'])} dependencies")
    print(f"Generated {len(analysis['mock_configurations'])} mock configurations")


if __name__ == "__main__":
    main()