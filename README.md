# AI-Powered Acceptance Test Generator

🤖 **Comprehensive automation system for generating acceptance tests for Spring Boot applications using AI**

## 🌟 Features

- **🔍 Intelligent Spring Boot Analysis**: Automatically scans projects for controllers, models, endpoints, and Swagger/OpenAPI definitions
- **🎯 AI-Powered Gherkin Generation**: Creates realistic, comprehensive BDD scenarios using OpenAI GPT-4
- **🔧 Complete Cucumber Framework**: Generates full test infrastructure with runners and build configurations
- **⚙️ Smart Step Definitions**: AI-generated step implementations without placeholders
- **🧪 Intelligent Test Execution**: Automated error detection, correction, and retry logic
- **📈 Iterative Improvement**: Multi-dimensional analysis with automatic enhancement cycles
- **🌐 Real-time Web Interface**: Flask Socket.IO dashboard for monitoring and visualization
- **📊 Comprehensive Analytics**: Quality scoring, coverage analysis, and improvement recommendations

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Spring Boot   │───▶│  Java Extractor │───▶│ Enhanced Scanner │
│     Project     │    │   & Analyzer    │    │  (AI-Enhanced)  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                        │
┌─────────────────┐    ┌─────────────────┐              ▼
│ Test Execution  │◀───│ Step Generator  │    ┌─────────────────┐
│     Agent       │    │  (AI-Powered)   │◀───│ Knowledge Store │
└─────────────────┘    └─────────────────┘    │   (SQLite DB)   │
         │                       │             └─────────────────┘
         ▼                       ▼                      │
┌─────────────────┐    ┌─────────────────┐              ▼
│ Test Analyzer & │    │ Cucumber Frame- │    ┌─────────────────┐
│   Improvement   │    │ work Generator  │◀───│ Gherkin Feature │
│     Cycles      │    │                 │    │   Generator     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                                               ▲
         ▼                                               │
┌─────────────────────────────────────────────────────────────────┐
│              Flask Socket.IO Web Interface                      │
│    Real-time Monitoring | Interactive Dashboards | Progress    │
└─────────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- Python 3.7+
- OpenAI API Key
- Java 8+ (for Spring Boot project analysis)
- Maven/Gradle (for test execution)

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd Agentic-Code-AcceptanceTester/agents
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment**
   ```bash
   export OPENAI_API_KEY='your-openai-api-key-here'
   ```

### Usage Examples

#### 🖥️ CLI Mode

**Basic acceptance test generation:**
```bash
python main.py /path/to/spring-boot-project
```

**Advanced configuration:**
```bash
python main.py /path/to/spring-project \
  --output ./my-tests \
  --max-cycles 5 \
  --verbose
```

#### 🌐 Web Interface Mode

**Start interactive dashboard:**
```bash
python main.py --web --port 8080
```

Then open: `http://localhost:8080`

**Available web endpoints:**
- `http://localhost:8080` - Main dashboard
- `http://localhost:8080/dashboard` - Workflow control panel
- `http://localhost:8080/project-analysis` - Project analysis tools
- `http://localhost:8080/test-execution` - Test execution monitoring
- `http://localhost:8080/reports` - Analysis reports and metrics

## 📋 Complete Workflow

### 1. **Project Scanning** 📊
- Recursively scans Spring Boot project directories
- Identifies controllers, models, services, and configurations
- Extracts REST endpoints and Swagger/OpenAPI definitions
- Analyzes dependencies and project structure

### 2. **Feature Generation** 🎯
- AI-powered Gherkin feature file creation
- Realistic scenario generation based on endpoint analysis
- Comprehensive test case coverage including edge cases
- Context-aware parameter validation and error handling

### 3. **Framework Setup** 🔧
- Complete Cucumber test project structure
- Maven/Gradle configuration with required dependencies
- Test runners and execution configuration
- Integration with Spring Boot Test framework

### 4. **Step Implementation** ⚙️
- AI-generated complete step definitions
- No placeholder code - ready-to-run implementations
- Intelligent categorization by functionality
- Context-aware assertion generation

### 5. **Test Execution** 🧪
- Automated test execution with error handling
- Intelligent error detection and auto-correction
- Compilation issue resolution
- Retry logic for flaky tests

### 6. **Analysis & Improvement** 📈
- Multi-dimensional quality scoring
- Coverage analysis and gap identification
- Iterative improvement cycles
- Automatic implementation of recommendations

## 🛠️ Configuration

### Environment Variables

```bash
# Required
export OPENAI_API_KEY='your-openai-api-key'

# Optional
export OUTPUT_DIR='./custom-output'
export MAX_IMPROVEMENT_CYCLES='5'
export WEB_INTERFACE_PORT='5000'
```

### Command Line Options

```bash
python main.py [PROJECT_PATH] [OPTIONS]

Arguments:
  PROJECT_PATH              Path to Spring Boot project

Options:
  -o, --output DIR          Output directory (default: ./acceptance-tests-output)
  -c, --max-cycles INT      Maximum improvement cycles (default: 3)
  --web                     Start web interface mode
  --port INT                Web interface port (default: 5000)
  --host STRING             Web interface host (default: localhost)
  -v, --verbose             Enable verbose output
  --version                 Show version information
```

## 📁 Output Structure

```
output/
├── complete_analysis_results.json    # Comprehensive analysis results
├── src/
│   └── test/
│       ├── java/
│       │   ├── runners/
│       │   │   └── CucumberTestRunner.java
│       │   └── stepdefinitions/
│       │       ├── ControllerSteps.java
│       │       ├── ModelSteps.java
│       │       └── CommonSteps.java
│       └── resources/
│           └── features/
│               ├── user-controller.feature
│               ├── product-controller.feature
│               └── order-controller.feature
├── pom.xml                           # Maven configuration
├── build.gradle                      # Gradle configuration (if applicable)
├── test-reports/                     # Cucumber test reports
├── coverage-reports/                 # Coverage analysis
└── improvement-recommendations.json   # Enhancement suggestions
```

## 🎯 Real-World Example

**Analyzing a Spring Boot E-commerce Project:**

```bash
# CLI approach
python main.py /path/to/ecommerce-spring-app \
  --output ./ecommerce-tests \
  --max-cycles 5

# Web interface approach
python main.py --web --port 8080
# Then upload project via web interface
```

**Expected Output for 20+ Endpoints:**
- 🎯 **15-25 feature files** with comprehensive scenarios
- ⚙️ **200+ step definitions** with complete implementations
- 🧪 **300+ test scenarios** covering happy paths and edge cases
- 📈 **85%+ quality score** after iterative improvements
- ⏱️ **15-30 minutes** complete generation time

## 🔧 Advanced Features

### Intelligent Error Handling
- **Compilation Error Auto-Fix**: Automatically resolves common Java compilation issues
- **Dependency Resolution**: Handles missing imports and package structures
- **Test Data Generation**: Creates realistic test data based on model analysis

### AI-Powered Improvements
- **Scenario Enhancement**: Suggests additional test cases based on code analysis
- **Performance Optimization**: Identifies and fixes slow test execution
- **Maintainability**: Refactors generated code for better organization

### Real-time Monitoring
- **Live Progress Updates**: Socket.IO-based real-time workflow status
- **Interactive Dashboards**: Visual progress indicators and metrics
- **Error Visualization**: Real-time error detection and resolution tracking

## 📊 Quality Metrics

The system provides comprehensive quality scoring across multiple dimensions:

- **Coverage Score** (0-100%): Endpoint and scenario coverage analysis
- **Quality Score** (0-100%): Code quality and test effectiveness
- **Performance Score** (0-100%): Test execution efficiency
- **Maintainability Score** (0-100%): Code organization and clarity
- **Overall Score**: Weighted average of all metrics

## 🔍 Troubleshooting

### Common Issues

**1. OpenAI API Rate Limits**
```bash
# Solution: Implement exponential backoff (already included)
# The system automatically handles rate limiting
```

**2. Java Compilation Errors**
```bash
# Solution: Enable auto-fix mode (default enabled)
# Check compilation logs in output/error_log.json
```

**3. Web Interface Not Starting**
```bash
# Check port availability
lsof -i :5000

# Try different port
python main.py --web --port 8080
```

**4. Memory Issues with Large Projects**
```bash
# Increase Python memory limits
export PYTHONMALLOC=malloc
ulimit -v 8192000
```

### Debug Mode

```bash
# Enable verbose logging
python main.py /path/to/project --verbose

# Check specific component logs
tail -f output/knowledge_store.log
tail -f output/test_execution.log
```

## 🚧 Development

### Running Tests
```bash
# Run component tests
python -m pytest tests/ -v

# Run integration tests
python test_integration.py
```

### Contributing
1. Fork the repository
2. Create feature branch: `git checkout -b feature/amazing-feature`
3. Commit changes: `git commit -m 'Add amazing feature'`
4. Push to branch: `git push origin feature/amazing-feature`
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🤝 Support

- **Documentation**: Check the `/docs` directory for detailed guides
- **Issues**: Open GitHub issues for bugs and feature requests
- **Community**: Join our discussion forum for questions and tips

## 🚀 Roadmap

- [ ] **Multi-language Support**: Extend beyond Java to Python, Node.js
- [ ] **Cloud Integration**: AWS/Azure deployment automation
- [ ] **CI/CD Pipeline**: GitHub Actions integration
- [ ] **Advanced AI Features**: Custom model fine-tuning
- [ ] **Performance Testing**: JMeter integration
- [ ] **Security Testing**: OWASP compliance checking

---

**Built with ❤️ for the Spring Boot community**

*Transform your Spring Boot testing workflow with AI-powered automation!*