# Java Spring Project Analyzer

A comprehensive tool for analyzing Java Spring Boot projects that extracts REST endpoints, creates minimal compilable subsets, and provides AI-powered explanations of endpoint functionality.

## Features

- **🔍 Java File Extraction**: Recursively finds and processes all Java files in a project
- **🌳 Code Structure Analysis**: Builds dependency graphs and package hierarchies
- **📝 File Content Mapping**: Creates comprehensive mapping of file names to contents
- **🍃 Spring Project Detection**: Automatically identifies Spring Boot projects
- **🔌 REST Endpoint Extraction**: Finds all REST endpoints with detailed information
- **📦 Minimal Project Creation**: Creates compilable subset with only endpoints and dependencies
- **⚙️ Compilation Validation**: Ensures the minimal project can compile successfully
- **🤖 AI-Powered Explanations**: Uses OpenAI to explain what each endpoint does (with intelligent chunking for large files)

## Installation

1. Clone or download this repository
2. Install dependencies:

```bash
pip install networkx openai tiktoken
```

## Usage

### Basic Usage

```bash
python main.py /path/to/your/spring/project
```

### Advanced Usage

```bash
python main.py /path/to/spring/project \
    --output ./analysis_results \
    --openai-key your_openai_api_key \
    --no-minimal \
    --no-ai
```

### Command Line Options

- `project_path`: Path to the Java Spring project to analyze (required)
- `-o, --output`: Output directory for analysis results (default: `{project_path}_analysis`)
- `--no-minimal`: Skip creating the minimal project subset
- `--no-ai`: Skip AI-powered endpoint explanations
- `--openai-key`: OpenAI API key for endpoint explanations (can also set `OPENAI_API_KEY` environment variable)

### Environment Variables

- `OPENAI_API_KEY`: Your OpenAI API key for endpoint explanations
- `JAVA_HOME`: Java installation directory (for compilation validation)
- `MAVEN_HOME` or `M2_HOME`: Maven installation (for Maven projects)
- `GRADLE_HOME`: Gradle installation (for Gradle projects)

## Output Structure

The analyzer creates a comprehensive analysis in the output directory:

```
analysis_results/
├── analysis_report.json          # Complete analysis results in JSON format
├── analysis_summary.md           # Human-readable summary report
├── endpoint_explanations.md      # AI-generated endpoint explanations
├── minimal_project/              # Minimal compilable project subset
│   ├── src/
│   ├── pom.xml (or build.gradle)
│   └── ...
└── dependency_graph.dot          # Dependency graph visualization
```

## How It Works

### 1. Java File Extraction
- Recursively scans the project directory for `.java` files
- Skips common non-source directories (`.git`, `target`, `build`, etc.)
- Creates a mapping of relative file paths to file contents

### 2. Code Structure Analysis
- Parses each Java file to extract:
  - Package declarations
  - Class names
  - Import statements
  - Inheritance relationships
  - Annotations
  - Methods and fields
- Builds a directed dependency graph
- Creates a hierarchical package tree

### 3. Spring Project Detection
Identifies Spring projects by checking for:
- Spring dependencies in `pom.xml` or `build.gradle`
- Spring configuration files (`application.properties`, etc.)
- Spring annotations in Java files
- Spring-related import statements

### 4. REST Endpoint Extraction
Finds REST endpoints by analyzing:
- `@RestController` and `@Controller` classes
- Method annotations: `@RequestMapping`, `@GetMapping`, `@PostMapping`, etc.
- Parameter annotations: `@RequestParam`, `@PathVariable`, `@RequestBody`, etc.
- HTTP methods, paths, and parameter types

### 5. Minimal Project Creation
Creates a subset containing only:
- Endpoint controller classes
- Model classes used as parameters or return types
- All dependencies of the above classes
- Essential configuration files
- Build files with minimal dependencies
- Auto-generated main application class (if needed)

### 6. Compilation Validation
- Attempts to compile the minimal project
- Supports Maven, Gradle, and plain javac compilation
- Provides detailed error reporting
- Attempts automatic fixes for common issues

### 7. AI-Powered Explanations
- Uses OpenAI to analyze each endpoint
- Provides explanations of functionality, parameters, and return values
- Identifies dependencies and potential issues
- Handles large files through intelligent chunking
- Generates confidence scores for each analysis

## Example Output

### Analysis Summary
```markdown
# Java Spring Project Analysis Report

## Project Information
- **Project Path:** /path/to/spring/project
- **Analysis Status:** ✅ Success

## Analysis Results

### 1. Java File Extraction
- **Files Found:** 45

### 2. Code Structure
- **Total Classes:** 38
- **Dependencies:** 127
- **Circular Dependencies:** 0

### 3. Spring Detection
- **Status:** ✅ Spring Project Detected
- **Spring Annotations:** 23
- **Build Configuration:** ✅

### 4. REST Endpoints
- **Total Endpoints:** 12
- **GET:** 8
- **POST:** 3
- **PUT:** 1
```

### Endpoint Explanation Example
```markdown
## GET /api/users/{id}

**Class:** UserController
**Method:** getUserById
**Confidence:** 0.89

### Explanation
This endpoint retrieves a specific user by their unique identifier.

### Functionality
The endpoint accepts a user ID as a path variable, validates the input,
queries the user repository, and returns the user data in JSON format.
If the user is not found, it returns a 404 Not Found response.

### Parameters
- id (Long): The unique identifier of the user to retrieve [@PathVariable]

### Return Value
Returns: User object containing user details (id, name, email, etc.)

### Dependencies
- UserService: Business logic for user operations
- UserRepository: Data access layer
- User: Model class representing user entity
```

## Module Architecture

The project is organized into modular components:

- **`java_extractor.py`**: Java file discovery and content extraction
- **`code_structure_graph.py`**: Dependency analysis and graph building
- **`spring_detector.py`**: Spring project identification
- **`endpoint_extractor.py`**: REST endpoint discovery and parsing
- **`minimal_project_creator.py`**: Subset project creation
- **`compilation_validator.py`**: Build validation and fixing
- **`ai_explainer.py`**: OpenAI integration for explanations
- **`main.py`**: Main orchestrator and CLI interface

## Requirements

- Python 3.7+
- Java Development Kit (JDK) for compilation validation
- Maven or Gradle (for respective project types)
- OpenAI API key (optional, for AI explanations)

## Limitations

- Focuses specifically on Spring Boot projects
- AI explanations require an OpenAI API key
- Compilation validation requires appropriate build tools
- Complex generic types may not be fully resolved
- Custom annotation processors are not supported

## Contributing

Contributions are welcome! Areas for improvement:

- Support for additional Java frameworks
- Enhanced dependency resolution
- Better error handling and recovery
- Performance optimizations for large projects
- Additional AI analysis features

## License

This project is provided as-is for educational and analysis purposes.

## Support

For issues or questions:
1. Check that all dependencies are properly installed
2. Ensure your Java project structure follows standard conventions
3. Verify that Spring annotations are properly used
4. Check that build files (pom.xml/build.gradle) are present and valid