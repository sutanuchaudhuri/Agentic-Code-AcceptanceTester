"""
Dependency Analysis & Mock Framework Demo
Demonstrates comprehensive dependency analysis and mock generation capabilities
"""

import os
import sys
from pathlib import Path
import json

# Import our system components
from dependency_analyzer import DependencyAnalyzer, DependencyType, MockType
from mock_framework_ui import MockFrameworkUI
from knowledge_store import KnowledgeStore


def demonstrate_dependency_analysis():
    """Demonstrate dependency analysis capabilities"""
    
    print("🎭 Dependency Analysis & Mock Framework Demo")
    print("=" * 60)
    
    # Initialize components
    knowledge_store = KnowledgeStore()
    openai_key = os.getenv('OPENAI_API_KEY', 'demo-key')
    
    # Initialize dependency analyzer
    analyzer = DependencyAnalyzer(openai_key, knowledge_store)
    
    print("\n📊 Dependency Analysis Capabilities:")
    print("   ✅ Spring component detection (@Component, @Service, @Repository, @Controller)")
    print("   ✅ Dependency injection analysis (@Autowired, constructor injection)")
    print("   ✅ External service integration detection (RestTemplate, WebClient, FeignClient)")
    print("   ✅ Database dependency analysis (DataSource, JPA, MongoDB)")
    print("   ✅ Message queue integration (Kafka, RabbitMQ, JMS)")
    print("   ✅ Cache dependency detection (Redis, EhCache)")
    print("   ✅ Security component analysis (@PreAuthorize, UserDetailsService)")
    
    print("\n🎯 Mock Framework Features:")
    print("   🎭 Mockito mock generation")
    print("   🌸 Spring Boot @MockBean integration")
    print("   🌐 WireMock server setup for REST clients")
    print("   🐳 TestContainers for databases and message queues")
    print("   🧪 Embedded database configurations")
    print("   📊 Intelligent mock recommendations based on dependency type")
    
    print("\n🖥️ Mock Framework UI Features:")
    print("   📊 Real-time dependency visualization")
    print("   🎛️ Interactive mock configuration")
    print("   📈 Dependency type distribution charts")
    print("   📄 Export mock configurations as Java test files")
    print("   🔄 Live mock generation and updates")
    print("   💾 Persistent mock configuration storage")
    
    # Show example dependency types and their recommended mocks
    print("\n📋 Dependency Type → Mock Recommendations:")
    print("   🛢️  Database (DataSource, JPA) → TestContainers, Embedded DB, Mockito")
    print("   🌐 REST Client (RestTemplate) → WireMock, Mockito")
    print("   📨 Message Queue (Kafka, Rabbit) → TestContainers, Mockito")
    print("   💾 Cache (Redis, EhCache) → Embedded Redis, Mockito")
    print("   🔐 Security (UserDetailsService) → Spring MockBean, Mockito")
    print("   🌸 Spring Component → Mockito, Spring MockBean")
    
    # Demo project structure analysis
    print("\n🏗️ Application Context Analysis:")
    print("   📱 Main application class detection")
    print("   📦 Component scan package identification")
    print("   ⚙️  Configuration class discovery")
    print("   🫘 Bean definition extraction")
    print("   🏷️  Active profile detection")
    print("   📋 Properties file mapping")
    
    print("\n🧪 Test Infrastructure Recommendations:")
    infrastructure_examples = [
        "TestContainers for database testing",
        "WireMock for HTTP service mocking",
        "Embedded message broker for queue testing",
        "Spring Boot Test for integration testing",
        "Mockito for unit testing",
        "JUnit 5 test framework",
        "AssertJ for fluent assertions"
    ]
    
    for infra in infrastructure_examples:
        print(f"   🔧 {infra}")
    
    return analyzer, knowledge_store


def demonstrate_mock_generation():
    """Demonstrate mock generation examples"""
    
    print("\n🎭 Mock Generation Examples:")
    print("=" * 40)
    
    # Example 1: Mockito Mock
    print("\n📝 Example 1: Mockito Mock for UserService")
    mockito_example = """
@Mock
private UserService userService;

@BeforeEach
void setUp() {
    MockitoAnnotations.openMocks(this);
}

@Test
void testGetUser() {
    // Test data setup
    User testUser = User.builder()
        .id(1L)
        .name("Test User")
        .email("test@example.com")
        .build();
    
    // Mock behavior
    when(userService.findById(1L)).thenReturn(testUser);
    
    // Test execution and verification
    verify(userService, times(1)).findById(1L);
}
"""
    print(mockito_example)
    
    # Example 2: WireMock for External Service
    print("\n📝 Example 2: WireMock for External API")
    wiremock_example = """
@RegisterExtension
static WireMockExtension wireMock = WireMockExtension.newInstance()
    .options(wireMockConfig().port(8089))
    .build();

@Test
void testExternalApiCall() {
    // Setup WireMock stub
    wireMock.stubFor(get(urlEqualTo("/api/users/1"))
        .willReturn(aResponse()
            .withStatus(200)
            .withHeader("Content-Type", "application/json")
            .withBody("{\\"id\\": 1, \\"name\\": \\"Test\\", \\"status\\": \\"active\\"}")));
    
    // Test execution
    // ... your test code here
    
    // Verification
    wireMock.verify(getRequestedFor(urlEqualTo("/api/users/1")));
}
"""
    print(wiremock_example)
    
    # Example 3: TestContainers for Database
    print("\n📝 Example 3: TestContainers for Database Testing")
    testcontainers_example = """
@Testcontainers
class DatabaseIntegrationTest {
    
    @Container
    static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:13")
            .withDatabaseName("testdb")
            .withUsername("test")
            .withPassword("test");
    
    @DynamicPropertySource
    static void configureProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
    
    @Test
    void testDatabaseOperations() {
        assertTrue(postgres.isRunning());
        // ... your database tests here
    }
}
"""
    print(testcontainers_example)


def demonstrate_ui_features():
    """Demonstrate UI capabilities"""
    
    print("\n🖥️ Mock Framework UI Capabilities:")
    print("=" * 45)
    
    print("\n🎯 Real-time Features:")
    print("   📊 Live dependency analysis progress")
    print("   🔄 Instant mock generation")
    print("   📈 Dynamic charts and visualizations")
    print("   💾 Persistent configuration storage")
    print("   🎛️ Interactive mock parameter tuning")
    
    print("\n🔌 Socket.IO Events:")
    ui_events = [
        "analyze_project - Start dependency analysis",
        "analysis_progress - Real-time analysis updates",
        "analysis_complete - Analysis results delivered",
        "generate_mock - Create mock for specific dependency",
        "mock_generated - Mock configuration created",
        "update_mock_config - Modify existing mock",
        "export_mocks - Download Java test files"
    ]
    
    for event in ui_events:
        print(f"   📡 {event}")
    
    print("\n📊 Visualization Components:")
    print("   🍩 Dependency types distribution (doughnut chart)")
    print("   📊 Mock types distribution (bar chart)")
    print("   📋 Interactive dependency list with mock actions")
    print("   🎭 Live mock configuration editor")
    print("   📄 Code preview with syntax highlighting")
    
    print("\n📄 Export Formats:")
    print("   ☕ Java test classes with complete mock setup")
    print("   📋 YAML configuration for test infrastructure")
    print("   📊 JSON format for configuration management")
    print("   🐳 Docker Compose for TestContainers")


def show_usage_examples():
    """Show usage examples for the system"""
    
    print("\n🚀 Usage Examples:")
    print("=" * 30)
    
    print("\n1️⃣ CLI Mode - Complete acceptance test generation with mocks:")
    print("   python main.py /path/to/spring-project --output ./test-output")
    
    print("\n2️⃣ Mock Framework UI Mode:")
    print("   python main.py --mock-ui --port 8080")
    print("   # Opens browser interface at http://localhost:8080")
    
    print("\n3️⃣ Web Interface Mode:")
    print("   python main.py --web --port 5000")
    print("   # Opens full acceptance test generation interface")
    
    print("\n4️⃣ Programmatic Usage:")
    programmatic_example = """
from dependency_analyzer import DependencyAnalyzer
from knowledge_store import KnowledgeStore

# Initialize components
knowledge_store = KnowledgeStore()
analyzer = DependencyAnalyzer(api_key, knowledge_store)

# Analyze project dependencies
analysis = analyzer.analyze_project_dependencies('/path/to/project')

# Access results
dependencies = analysis['dependencies']
mocks = analysis['mock_configurations']
spring_components = analysis['spring_components']
"""
    print(programmatic_example)
    
    print("\n5️⃣ Integration with Existing Test Suite:")
    integration_example = """
# Add to your existing test project
# 1. Run dependency analysis
# 2. Generate mock configurations
# 3. Export Java test files
# 4. Integrate with your Maven/Gradle build
# 5. Run with your CI/CD pipeline
"""
    print(integration_example)


def main():
    """Main demonstration function"""
    
    # Run demonstrations
    analyzer, knowledge_store = demonstrate_dependency_analysis()
    demonstrate_mock_generation()
    demonstrate_ui_features()
    show_usage_examples()
    
    print("\n🎯 Quick Start:")
    print("=" * 20)
    print("1. Set OPENAI_API_KEY environment variable")
    print("2. Install dependencies: pip install -r requirements.txt")
    print("3. Run Mock Framework UI: python main.py --mock-ui")
    print("4. Open http://localhost:5000 in your browser")
    print("5. Enter your Spring Boot project path")
    print("6. Click 'Analyze Dependencies'")
    print("7. Generate mocks for your dependencies")
    print("8. Export Java test files")
    
    print("\n💡 Pro Tips:")
    print("   🎯 Use dependency analysis before writing acceptance tests")
    print("   🎭 Generate mocks for external dependencies first")
    print("   🔄 Use real-time UI for iterative mock development")
    print("   📊 Export configurations for team collaboration")
    print("   🧪 Integrate with existing test infrastructure")
    
    print("\n✨ Features Summary:")
    features = [
        "✅ Comprehensive Spring Boot dependency analysis",
        "✅ Intelligent mock framework recommendations",
        "✅ Real-time web interface with Socket.IO",
        "✅ Multiple mock types (Mockito, WireMock, TestContainers)",
        "✅ Export to Java test files",
        "✅ Persistent configuration storage",
        "✅ Interactive charts and visualizations",
        "✅ CLI and web interface modes",
        "✅ Integration with acceptance test generation",
        "✅ AI-powered test data generation"
    ]
    
    for feature in features:
        print(f"   {feature}")
    
    print(f"\n🎉 Dependency Analysis & Mock Framework Demo Complete!")
    print("Ready to analyze your Spring Boot projects and generate comprehensive mocks!")


if __name__ == "__main__":
    main()