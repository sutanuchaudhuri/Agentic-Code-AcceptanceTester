"""
Test Execution Agent
Orchestrates Cucumber test execution with intelligent error detection and auto-correction
"""

import os
import re
import json
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import threading
import queue
import xml.etree.ElementTree as ET

from knowledge_store import KnowledgeStore
from step_definition_generator import StepDefinitionGenerator


class TestExecutionStatus(Enum):
    """Test execution status"""
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"


class ErrorType(Enum):
    """Types of test execution errors"""
    COMPILATION_ERROR = "compilation_error"
    STEP_DEFINITION_MISSING = "step_definition_missing"
    DEPENDENCY_ERROR = "dependency_error"
    RUNTIME_ERROR = "runtime_error"
    ASSERTION_FAILURE = "assertion_failure"
    TIMEOUT_ERROR = "timeout_error"
    CONFIGURATION_ERROR = "configuration_error"


@dataclass
class TestError:
    """Represents a test execution error"""
    error_type: ErrorType
    file_path: Optional[str]
    line_number: Optional[int]
    error_message: str
    stack_trace: str
    suggested_fix: Optional[str] = None
    auto_fixable: bool = False


@dataclass
class TestResult:
    """Represents test execution results"""
    scenario_name: str
    feature_name: str
    status: TestExecutionStatus
    duration_ms: int
    error: Optional[TestError] = None
    steps_passed: int = 0
    steps_failed: int = 0
    steps_skipped: int = 0


@dataclass
class ExecutionReport:
    """Complete test execution report"""
    execution_id: str
    start_time: str
    end_time: str
    total_duration_ms: int
    total_scenarios: int
    passed_scenarios: int
    failed_scenarios: int
    skipped_scenarios: int
    test_results: List[TestResult] = field(default_factory=list)
    errors: List[TestError] = field(default_factory=list)
    auto_fixes_applied: List[str] = field(default_factory=list)
    compilation_attempts: int = 0
    max_compilation_attempts: int = 3


class TestExecutionAgent:
    """Orchestrates test execution with intelligent error handling and auto-correction"""
    
    def __init__(self, openai_api_key: str, knowledge_store: KnowledgeStore,
                 step_generator: StepDefinitionGenerator):
        self.openai_api_key = openai_api_key
        self.knowledge_store = knowledge_store
        self.step_generator = step_generator
        
        # Execution tracking
        self.current_execution: Optional[ExecutionReport] = None
        self.execution_queue = queue.Queue()
        self.status_callbacks = []
        
        # Error patterns for intelligent detection
        self.error_patterns = self._initialize_error_patterns()
        
        # Auto-fix strategies
        self.auto_fix_strategies = self._initialize_auto_fix_strategies()
        
        # Maven/Gradle detection
        self.build_tool = None
        
    def execute_tests(self, test_project_path: str, 
                     features_filter: Optional[str] = None,
                     tags_filter: Optional[str] = None,
                     parallel: bool = False,
                     timeout_minutes: int = 30) -> ExecutionReport:
        """Execute Cucumber tests with intelligent error handling"""
        
        print("🧪 Starting test execution with intelligent error handling...")
        
        # Initialize execution report
        execution_id = f"exec_{int(time.time())}"
        self.current_execution = ExecutionReport(
            execution_id=execution_id,
            start_time=time.strftime("%Y-%m-%d %H:%M:%S"),
            end_time="",
            total_duration_ms=0,
            total_scenarios=0,
            passed_scenarios=0,
            failed_scenarios=0,
            skipped_scenarios=0
        )
        
        start_time = time.time()
        
        try:
            # Validate project structure
            self._validate_project_structure(test_project_path)
            
            # Detect build tool
            self.build_tool = self._detect_build_tool(test_project_path)
            print(f"   🔧 Detected build tool: {self.build_tool}")
            
            # Pre-execution validation
            validation_errors = self._pre_execution_validation(test_project_path)
            if validation_errors:
                print(f"   ⚠️ Found {len(validation_errors)} validation errors, attempting fixes...")
                self._auto_fix_validation_errors(test_project_path, validation_errors)
            
            # Execute tests with retry logic
            success = False
            attempt = 0
            
            while not success and attempt < self.current_execution.max_compilation_attempts:
                attempt += 1
                self.current_execution.compilation_attempts = attempt
                
                print(f"   🏃 Test execution attempt {attempt}/{self.current_execution.max_compilation_attempts}")
                
                # Run tests
                execution_result = self._run_cucumber_tests(
                    test_project_path, features_filter, tags_filter, parallel, timeout_minutes
                )
                
                if execution_result['success']:
                    success = True
                    self._parse_test_results(execution_result['reports_path'])
                else:
                    # Analyze errors and attempt auto-fix
                    errors = self._analyze_execution_errors(execution_result['output'])
                    self.current_execution.errors.extend(errors)
                    
                    if attempt < self.current_execution.max_compilation_attempts:
                        fixes_applied = self._auto_fix_errors(test_project_path, errors)
                        self.current_execution.auto_fixes_applied.extend(fixes_applied)
                        
                        if fixes_applied:
                            print(f"     🔧 Applied {len(fixes_applied)} auto-fixes, retrying...")
                        else:
                            print(f"     ❌ No auto-fixes available, stopping execution")
                            break
                    else:
                        print(f"     ❌ Max compilation attempts reached")
            
            if not success:
                print("   ❌ Test execution failed after all attempts")
            else:
                print("   ✅ Test execution completed successfully")
            
        except Exception as e:
            print(f"   ❌ Test execution error: {e}")
            self.current_execution.errors.append(TestError(
                error_type=ErrorType.RUNTIME_ERROR,
                file_path=None,
                line_number=None,
                error_message=str(e),
                stack_trace="",
                auto_fixable=False
            ))
        
        finally:
            # Finalize execution report
            end_time = time.time()
            self.current_execution.end_time = time.strftime("%Y-%m-%d %H:%M:%S")
            self.current_execution.total_duration_ms = int((end_time - start_time) * 1000)
            
            # Generate comprehensive report
            self._generate_execution_summary()
            
            # Store execution results
            self._store_execution_results()
        
        return self.current_execution
    
    def _validate_project_structure(self, project_path: str) -> None:
        """Validate test project structure"""
        
        project_path = Path(project_path)
        
        required_paths = [
            project_path / "src" / "test" / "java",
            project_path / "src" / "test" / "resources",
            project_path / "src" / "test" / "resources" / "features"
        ]
        
        for path in required_paths:
            if not path.exists():
                raise FileNotFoundError(f"Required path not found: {path}")
        
        # Check for pom.xml or build.gradle
        if not (project_path / "pom.xml").exists() and not (project_path / "build.gradle").exists():
            raise FileNotFoundError("No build file found (pom.xml or build.gradle)")
    
    def _detect_build_tool(self, project_path: str) -> str:
        """Detect build tool (Maven or Gradle)"""
        
        project_path = Path(project_path)
        
        if (project_path / "pom.xml").exists():
            return "maven"
        elif (project_path / "build.gradle").exists():
            return "gradle"
        else:
            raise ValueError("No supported build tool detected")
    
    def _pre_execution_validation(self, project_path: str) -> List[TestError]:
        """Perform pre-execution validation"""
        
        errors = []
        project_path = Path(project_path)
        
        # Check Java compilation
        try:
            if self.build_tool == "maven":
                result = subprocess.run(
                    ["mvn", "test-compile", "-q"],
                    cwd=project_path,
                    capture_output=True,
                    text=True,
                    timeout=120
                )
            else:  # gradle
                result = subprocess.run(
                    ["./gradlew", "testClasses"],
                    cwd=project_path,
                    capture_output=True,
                    text=True,
                    timeout=120
                )
            
            if result.returncode != 0:
                compilation_errors = self._parse_compilation_errors(result.stderr)
                errors.extend(compilation_errors)
                
        except subprocess.TimeoutExpired:
            errors.append(TestError(
                error_type=ErrorType.TIMEOUT_ERROR,
                file_path=None,
                line_number=None,
                error_message="Compilation timeout",
                stack_trace="",
                auto_fixable=False
            ))
        
        return errors
    
    def _run_cucumber_tests(self, project_path: str, features_filter: Optional[str],
                           tags_filter: Optional[str], parallel: bool, 
                           timeout_minutes: int) -> Dict[str, Any]:
        """Run Cucumber tests and capture results"""
        
        project_path = Path(project_path)
        
        # Build command based on build tool
        if self.build_tool == "maven":
            cmd = ["mvn", "test"]
            
            # Add filters
            if features_filter:
                cmd.extend([f"-Dcucumber.options=--glue com.example.test.stepdefinitions {features_filter}"])
            if tags_filter:
                cmd.extend([f"-Dcucumber.filter.tags={tags_filter}"])
            if parallel:
                cmd.extend(["-Dcucumber.execution.parallel.enabled=true"])
                
        else:  # gradle
            cmd = ["./gradlew", "test"]
            
            # Add filters for Gradle
            if features_filter:
                cmd.extend([f"-Dcucumber.features={features_filter}"])
            if tags_filter:
                cmd.extend([f"-Dcucumber.filter.tags={tags_filter}"])
        
        print(f"     🚀 Executing: {' '.join(cmd)}")
        
        try:
            # Run tests with real-time output capture
            result = subprocess.run(
                cmd,
                cwd=project_path,
                capture_output=True,
                text=True,
                timeout=timeout_minutes * 60
            )
            
            # Determine reports path
            if self.build_tool == "maven":
                reports_path = project_path / "target" / "cucumber-reports"
            else:
                reports_path = project_path / "build" / "reports" / "cucumber"
            
            return {
                'success': result.returncode == 0,
                'returncode': result.returncode,
                'stdout': result.stdout,
                'stderr': result.stderr,
                'output': result.stdout + result.stderr,
                'reports_path': str(reports_path)
            }
            
        except subprocess.TimeoutExpired as e:
            return {
                'success': False,
                'returncode': -1,
                'stdout': '',
                'stderr': f'Test execution timeout after {timeout_minutes} minutes',
                'output': f'Test execution timeout after {timeout_minutes} minutes',
                'reports_path': ''
            }
    
    def _analyze_execution_errors(self, output: str) -> List[TestError]:
        """Analyze execution output for errors"""
        
        errors = []
        lines = output.split('\\n')
        
        for i, line in enumerate(lines):
            # Check each error pattern
            for error_type, patterns in self.error_patterns.items():
                for pattern in patterns:
                    if re.search(pattern, line, re.IGNORECASE):
                        error = self._extract_error_details(error_type, line, lines, i)
                        if error:
                            errors.append(error)
        
        return errors
    
    def _extract_error_details(self, error_type: ErrorType, error_line: str,
                              all_lines: List[str], line_index: int) -> Optional[TestError]:
        """Extract detailed error information"""
        
        # Extract stack trace (next few lines)
        stack_trace_lines = []
        for i in range(line_index, min(line_index + 10, len(all_lines))):
            line = all_lines[i]
            if line.strip().startswith('at ') or 'Exception' in line or 'Error' in line:
                stack_trace_lines.append(line)
            elif stack_trace_lines and not line.strip():
                break
        
        stack_trace = '\\n'.join(stack_trace_lines)
        
        # Extract file path and line number
        file_match = re.search(r'at\\s+[\\w\\.]+\\(([\\w\\.]+\\.java):(\\d+)\\)', stack_trace)
        file_path = file_match.group(1) if file_match else None
        line_number = int(file_match.group(2)) if file_match else None
        
        # Determine if auto-fixable
        auto_fixable = error_type in [
            ErrorType.STEP_DEFINITION_MISSING,
            ErrorType.COMPILATION_ERROR,
            ErrorType.DEPENDENCY_ERROR
        ]
        
        return TestError(
            error_type=error_type,
            file_path=file_path,
            line_number=line_number,
            error_message=error_line.strip(),
            stack_trace=stack_trace,
            auto_fixable=auto_fixable
        )
    
    def _auto_fix_validation_errors(self, project_path: str, errors: List[TestError]) -> None:
        """Auto-fix validation errors"""
        
        for error in errors:
            if error.auto_fixable:
                fix_applied = self._apply_auto_fix(project_path, error)
                if fix_applied:
                    self.current_execution.auto_fixes_applied.append(fix_applied)
    
    def _auto_fix_errors(self, project_path: str, errors: List[TestError]) -> List[str]:
        """Auto-fix execution errors"""
        
        fixes_applied = []
        
        for error in errors:
            if error.auto_fixable:
                fix_applied = self._apply_auto_fix(project_path, error)
                if fix_applied:
                    fixes_applied.append(fix_applied)
                    print(f"     🔧 Applied fix: {fix_applied}")
        
        return fixes_applied
    
    def _apply_auto_fix(self, project_path: str, error: TestError) -> Optional[str]:
        """Apply auto-fix for specific error"""
        
        project_path = Path(project_path)
        
        if error.error_type == ErrorType.STEP_DEFINITION_MISSING:
            return self._fix_missing_step_definition(project_path, error)
        
        elif error.error_type == ErrorType.COMPILATION_ERROR:
            return self._fix_compilation_error(project_path, error)
        
        elif error.error_type == ErrorType.DEPENDENCY_ERROR:
            return self._fix_dependency_error(project_path, error)
        
        return None
    
    def _fix_missing_step_definition(self, project_path: Path, error: TestError) -> Optional[str]:
        """Fix missing step definition"""
        
        # Extract step text from error message
        step_match = re.search(r'You can implement missing steps with the snippets below:\\n\\n(.+?)\\n', error.error_message)
        if not step_match:
            return None
        
        step_text = step_match.group(1).strip()
        
        # Generate step definition using AI
        try:
            from enhanced_spring_scanner import ControllerClass, ModelClass
            
            # Get project context (simplified for this example)
            controllers = []  # Would load from project analysis
            models = []      # Would load from project analysis
            features = []    # Would load from features
            
            step_def = self.step_generator._generate_single_step_definition(
                step_text, "missing_steps", controllers, models, features
            )
            
            if step_def:
                # Find appropriate step definition file or create new one
                step_def_file = self._find_or_create_step_definition_file(project_path, step_text)
                
                # Add step definition to file
                self._add_step_definition_to_file(step_def_file, step_def)
                
                return f"Generated missing step definition for: {step_text}"
        
        except Exception as e:
            print(f"     ⚠️ Failed to generate step definition: {e}")
        
        return None
    
    def _fix_compilation_error(self, project_path: Path, error: TestError) -> Optional[str]:
        """Fix compilation errors"""
        
        if not error.file_path:
            return None
        
        # Find the actual file
        java_files = list(project_path.rglob(error.file_path))
        if not java_files:
            return None
        
        file_path = java_files[0]
        
        try:
            # Read file content
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Apply common compilation fixes
            fixed_content = self._apply_compilation_fixes(content, error)
            
            if fixed_content != content:
                # Write fixed content
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(fixed_content)
                
                return f"Fixed compilation error in {error.file_path}"
        
        except Exception as e:
            print(f"     ⚠️ Failed to fix compilation error: {e}")
        
        return None
    
    def _apply_compilation_fixes(self, content: str, error: TestError) -> str:
        """Apply common compilation fixes"""
        
        # Fix missing imports
        if "cannot find symbol" in error.error_message:
            if "TestRestTemplate" in error.error_message:
                content = self._add_import_if_missing(content, "org.springframework.boot.test.web.client.TestRestTemplate")
            elif "ObjectMapper" in error.error_message:
                content = self._add_import_if_missing(content, "com.fasterxml.jackson.databind.ObjectMapper")
            elif "HttpHeaders" in error.error_message:
                content = self._add_import_if_missing(content, "org.springframework.http.HttpHeaders")
        
        # Fix method visibility issues
        if "cannot access" in error.error_message:
            content = re.sub(r'private\\s+(void\\s+\\w+\\s*\\([^)]*\\))', r'public \\1', content)
        
        # Fix missing annotations
        if "Autowired" in error.error_message:
            content = self._add_import_if_missing(content, "org.springframework.beans.factory.annotation.Autowired")
        
        return content
    
    def _add_import_if_missing(self, content: str, import_statement: str) -> str:
        """Add import statement if not already present"""
        
        if f"import {import_statement};" not in content:
            # Find the last import or package statement
            lines = content.split('\\n')
            insert_index = 0
            
            for i, line in enumerate(lines):
                if line.startswith('import ') or line.startswith('package '):
                    insert_index = i + 1
            
            lines.insert(insert_index, f"import {import_statement};")
            content = '\\n'.join(lines)
        
        return content
    
    def _fix_dependency_error(self, project_path: Path, error: TestError) -> Optional[str]:
        """Fix dependency errors"""
        
        # Check for missing dependencies in pom.xml or build.gradle
        if self.build_tool == "maven":
            pom_path = project_path / "pom.xml"
            if pom_path.exists():
                return self._fix_maven_dependencies(pom_path, error)
        else:
            gradle_path = project_path / "build.gradle"
            if gradle_path.exists():
                return self._fix_gradle_dependencies(gradle_path, error)
        
        return None
    
    def _fix_maven_dependencies(self, pom_path: Path, error: TestError) -> Optional[str]:
        """Fix Maven dependencies"""
        
        try:
            # Parse pom.xml
            tree = ET.parse(pom_path)
            root = tree.getroot()
            
            # Find dependencies section
            ns = {'maven': 'http://maven.apache.org/POM/4.0.0'}
            dependencies = root.find('.//maven:dependencies', ns)
            
            if dependencies is None:
                # Create dependencies section if it doesn't exist
                dependencies = ET.SubElement(root, 'dependencies')
            
            # Add missing dependencies based on error
            missing_deps = self._identify_missing_dependencies(error.error_message)
            
            for dep in missing_deps:
                if not self._dependency_exists_in_pom(dependencies, dep, ns):
                    self._add_maven_dependency(dependencies, dep, ns)
            
            # Write back to file
            tree.write(pom_path, encoding='utf-8', xml_declaration=True)
            
            if missing_deps:
                return f"Added {len(missing_deps)} missing Maven dependencies"
        
        except Exception as e:
            print(f"     ⚠️ Failed to fix Maven dependencies: {e}")
        
        return None
    
    def _parse_compilation_errors(self, stderr: str) -> List[TestError]:
        """Parse compilation errors from build output"""
        
        errors = []
        lines = stderr.split('\\n')
        
        for i, line in enumerate(lines):
            if 'error:' in line.lower() or 'compilation failure' in line.lower():
                error = TestError(
                    error_type=ErrorType.COMPILATION_ERROR,
                    file_path=self._extract_file_from_error(line),
                    line_number=self._extract_line_number_from_error(line),
                    error_message=line.strip(),
                    stack_trace=self._get_error_context(lines, i),
                    auto_fixable=True
                )
                errors.append(error)
        
        return errors
    
    def _parse_test_results(self, reports_path: str) -> None:
        """Parse test results from Cucumber reports"""
        
        reports_path = Path(reports_path)
        
        # Parse JSON report if available
        json_report = reports_path / "cucumber-report.json"
        if json_report.exists():
            self._parse_json_report(json_report)
        
        # Parse JUnit XML report if available
        xml_report = reports_path / "cucumber-report.xml"
        if xml_report.exists():
            self._parse_xml_report(xml_report)
    
    def _parse_json_report(self, json_report_path: Path) -> None:
        """Parse Cucumber JSON report"""
        
        try:
            with open(json_report_path, 'r', encoding='utf-8') as f:
                report_data = json.load(f)
            
            for feature in report_data:
                feature_name = feature.get('name', 'Unknown Feature')
                
                for element in feature.get('elements', []):
                    scenario_name = element.get('name', 'Unknown Scenario')
                    
                    # Calculate scenario status and duration
                    steps = element.get('steps', [])
                    total_duration = sum(step.get('result', {}).get('duration', 0) for step in steps)
                    
                    passed_steps = sum(1 for step in steps if step.get('result', {}).get('status') == 'passed')
                    failed_steps = sum(1 for step in steps if step.get('result', {}).get('status') == 'failed')
                    skipped_steps = sum(1 for step in steps if step.get('result', {}).get('status') == 'skipped')
                    
                    # Determine overall scenario status
                    if failed_steps > 0:
                        status = TestExecutionStatus.FAILED
                    elif skipped_steps > 0:
                        status = TestExecutionStatus.SKIPPED
                    else:
                        status = TestExecutionStatus.PASSED
                    
                    # Extract error information if failed
                    error = None
                    if status == TestExecutionStatus.FAILED:
                        for step in steps:
                            step_result = step.get('result', {})
                            if step_result.get('status') == 'failed':
                                error_message = step_result.get('error_message', 'Unknown error')
                                error = TestError(
                                    error_type=ErrorType.ASSERTION_FAILURE,
                                    file_path=None,
                                    line_number=None,
                                    error_message=error_message,
                                    stack_trace=error_message,
                                    auto_fixable=False
                                )
                                break
                    
                    # Create test result
                    test_result = TestResult(
                        scenario_name=scenario_name,
                        feature_name=feature_name,
                        status=status,
                        duration_ms=int(total_duration / 1000000),  # Convert nanoseconds to milliseconds
                        error=error,
                        steps_passed=passed_steps,
                        steps_failed=failed_steps,
                        steps_skipped=skipped_steps
                    )
                    
                    self.current_execution.test_results.append(test_result)
            
            # Update execution summary
            self._update_execution_summary()
            
        except Exception as e:
            print(f"     ⚠️ Failed to parse JSON report: {e}")
    
    def _update_execution_summary(self) -> None:
        """Update execution summary statistics"""
        
        self.current_execution.total_scenarios = len(self.current_execution.test_results)
        self.current_execution.passed_scenarios = sum(
            1 for result in self.current_execution.test_results 
            if result.status == TestExecutionStatus.PASSED
        )
        self.current_execution.failed_scenarios = sum(
            1 for result in self.current_execution.test_results 
            if result.status == TestExecutionStatus.FAILED
        )
        self.current_execution.skipped_scenarios = sum(
            1 for result in self.current_execution.test_results 
            if result.status == TestExecutionStatus.SKIPPED
        )
    
    def _generate_execution_summary(self) -> None:
        """Generate comprehensive execution summary"""
        
        print("\\n" + "="*80)
        print("🧪 TEST EXECUTION SUMMARY")
        print("="*80)
        print(f"Execution ID: {self.current_execution.execution_id}")
        print(f"Duration: {self.current_execution.total_duration_ms / 1000:.2f} seconds")
        print(f"Compilation Attempts: {self.current_execution.compilation_attempts}")
        print()
        print(f"📊 SCENARIOS:")
        print(f"  Total: {self.current_execution.total_scenarios}")
        print(f"  ✅ Passed: {self.current_execution.passed_scenarios}")
        print(f"  ❌ Failed: {self.current_execution.failed_scenarios}")
        print(f"  ⏭️ Skipped: {self.current_execution.skipped_scenarios}")
        print()
        
        if self.current_execution.auto_fixes_applied:
            print(f"🔧 AUTO-FIXES APPLIED ({len(self.current_execution.auto_fixes_applied)}):")
            for fix in self.current_execution.auto_fixes_applied:
                print(f"  • {fix}")
            print()
        
        if self.current_execution.errors:
            print(f"❌ ERRORS ENCOUNTERED ({len(self.current_execution.errors)}):")
            for error in self.current_execution.errors:
                print(f"  • {error.error_type.value}: {error.error_message}")
            print()
        
        # Success rate
        if self.current_execution.total_scenarios > 0:
            success_rate = (self.current_execution.passed_scenarios / self.current_execution.total_scenarios) * 100
            print(f"📈 SUCCESS RATE: {success_rate:.1f}%")
        
        print("="*80)
    
    def _store_execution_results(self) -> None:
        """Store execution results in knowledge store"""
        
        try:
            # Store execution summary
            execution_data = {
                'execution_id': self.current_execution.execution_id,
                'start_time': self.current_execution.start_time,
                'end_time': self.current_execution.end_time,
                'duration_ms': self.current_execution.total_duration_ms,
                'total_scenarios': self.current_execution.total_scenarios,
                'passed_scenarios': self.current_execution.passed_scenarios,
                'failed_scenarios': self.current_execution.failed_scenarios,
                'compilation_attempts': self.current_execution.compilation_attempts,
                'auto_fixes_count': len(self.current_execution.auto_fixes_applied)
            }
            
            self.knowledge_store.store_ai_analysis(
                f"execution_{self.current_execution.execution_id}",
                "test_execution",
                execution_data,
                execution_data,
                1.0
            )
            
        except Exception as e:
            print(f"     ⚠️ Failed to store execution results: {e}")
    
    def _initialize_error_patterns(self) -> Dict[ErrorType, List[str]]:
        """Initialize error detection patterns"""
        
        return {
            ErrorType.COMPILATION_ERROR: [
                r'error:\\s*cannot find symbol',
                r'error:\\s*package .* does not exist',
                r'error:\\s*method .* cannot be applied',
                r'compilation failure',
                r'BUILD FAILURE.*compilation'
            ],
            ErrorType.STEP_DEFINITION_MISSING: [
                r'You can implement missing steps',
                r'Undefined step:',
                r'No step definition found',
                r'io\\.cucumber\\.junit\\.UndefinedStepException'
            ],
            ErrorType.DEPENDENCY_ERROR: [
                r'ClassNotFoundException',
                r'NoClassDefFoundError',
                r'Could not resolve dependencies',
                r'Dependency .* not found'
            ],
            ErrorType.RUNTIME_ERROR: [
                r'Exception in thread',
                r'RuntimeException',
                r'NullPointerException',
                r'IllegalArgumentException'
            ],
            ErrorType.ASSERTION_FAILURE: [
                r'AssertionError',
                r'AssertionFailedError',
                r'Expected .* but was',
                r'Assertion failed'
            ],
            ErrorType.TIMEOUT_ERROR: [
                r'TimeoutException',
                r'Test timeout',
                r'Execution timeout'
            ],
            ErrorType.CONFIGURATION_ERROR: [
                r'Configuration error',
                r'Invalid configuration',
                r'Bean creation failed'
            ]
        }
    
    def _initialize_auto_fix_strategies(self) -> Dict[ErrorType, str]:
        """Initialize auto-fix strategies"""
        
        return {
            ErrorType.STEP_DEFINITION_MISSING: "generate_missing_step_definition",
            ErrorType.COMPILATION_ERROR: "fix_compilation_issues",
            ErrorType.DEPENDENCY_ERROR: "resolve_dependencies"
        }
    
    def _find_or_create_step_definition_file(self, project_path: Path, step_text: str) -> Path:
        """Find appropriate step definition file or create new one"""
        
        # Simple implementation - find existing step definition file
        step_def_dir = project_path / "src" / "test" / "java"
        step_def_files = list(step_def_dir.rglob("*StepDefinitions.java"))
        
        if step_def_files:
            return step_def_files[0]  # Use first available
        
        # Create new file
        new_file = step_def_dir / "GeneratedStepDefinitions.java"
        new_file.parent.mkdir(parents=True, exist_ok=True)
        
        return new_file
    
    def _add_step_definition_to_file(self, file_path: Path, step_def) -> None:
        """Add step definition to Java file"""
        
        # This would implement the logic to add the step definition
        # to an existing Java class file
        pass
    
    def _extract_file_from_error(self, error_line: str) -> Optional[str]:
        """Extract file path from error line"""
        
        file_match = re.search(r'([\\w/]+\\.java)', error_line)
        return file_match.group(1) if file_match else None
    
    def _extract_line_number_from_error(self, error_line: str) -> Optional[int]:
        """Extract line number from error line"""
        
        line_match = re.search(r':(\\d+):', error_line)
        return int(line_match.group(1)) if line_match else None
    
    def _get_error_context(self, lines: List[str], error_index: int) -> str:
        """Get error context from surrounding lines"""
        
        start = max(0, error_index - 2)
        end = min(len(lines), error_index + 3)
        return '\\n'.join(lines[start:end])
    
    def _parse_xml_report(self, xml_report_path: Path) -> None:
        """Parse JUnit XML report"""
        
        try:
            tree = ET.parse(xml_report_path)
            root = tree.getroot()
            
            for testcase in root.findall('.//testcase'):
                scenario_name = testcase.get('name', 'Unknown Scenario')
                feature_name = testcase.get('classname', 'Unknown Feature')
                duration_ms = int(float(testcase.get('time', '0')) * 1000)
                
                # Check for failures or errors
                failure = testcase.find('failure')
                error_elem = testcase.find('error')
                
                if failure is not None:
                    status = TestExecutionStatus.FAILED
                    error = TestError(
                        error_type=ErrorType.ASSERTION_FAILURE,
                        file_path=None,
                        line_number=None,
                        error_message=failure.get('message', 'Test failed'),
                        stack_trace=failure.text or '',
                        auto_fixable=False
                    )
                elif error_elem is not None:
                    status = TestExecutionStatus.ERROR
                    error = TestError(
                        error_type=ErrorType.RUNTIME_ERROR,
                        file_path=None,
                        line_number=None,
                        error_message=error_elem.get('message', 'Test error'),
                        stack_trace=error_elem.text or '',
                        auto_fixable=False
                    )
                else:
                    status = TestExecutionStatus.PASSED
                    error = None
                
                test_result = TestResult(
                    scenario_name=scenario_name,
                    feature_name=feature_name,
                    status=status,
                    duration_ms=duration_ms,
                    error=error
                )
                
                self.current_execution.test_results.append(test_result)
            
            self._update_execution_summary()
            
        except Exception as e:
            print(f"     ⚠️ Failed to parse XML report: {e}")
    
    def _identify_missing_dependencies(self, error_message: str) -> List[Dict[str, str]]:
        """Identify missing dependencies from error message"""
        
        dependencies = []
        
        if "TestRestTemplate" in error_message:
            dependencies.append({
                'groupId': 'org.springframework.boot',
                'artifactId': 'spring-boot-starter-test',
                'scope': 'test'
            })
        
        if "ObjectMapper" in error_message:
            dependencies.append({
                'groupId': 'com.fasterxml.jackson.core',
                'artifactId': 'jackson-databind'
            })
        
        return dependencies
    
    def _dependency_exists_in_pom(self, dependencies_elem, dep: Dict[str, str], ns: Dict[str, str]) -> bool:
        """Check if dependency exists in pom.xml"""
        
        for dependency in dependencies_elem.findall('.//maven:dependency', ns):
            group_id = dependency.find('maven:groupId', ns)
            artifact_id = dependency.find('maven:artifactId', ns)
            
            if (group_id is not None and group_id.text == dep['groupId'] and
                artifact_id is not None and artifact_id.text == dep['artifactId']):
                return True
        
        return False
    
    def _add_maven_dependency(self, dependencies_elem, dep: Dict[str, str], ns: Dict[str, str]) -> None:
        """Add Maven dependency to pom.xml"""
        
        dependency = ET.SubElement(dependencies_elem, 'dependency')
        
        group_id = ET.SubElement(dependency, 'groupId')
        group_id.text = dep['groupId']
        
        artifact_id = ET.SubElement(dependency, 'artifactId')
        artifact_id.text = dep['artifactId']
        
        if 'scope' in dep:
            scope = ET.SubElement(dependency, 'scope')
            scope.text = dep['scope']
    
    def _fix_gradle_dependencies(self, gradle_path: Path, error: TestError) -> Optional[str]:
        """Fix Gradle dependencies"""
        
        # Implementation for Gradle dependency fixes
        # Similar to Maven but for build.gradle format
        return None


if __name__ == "__main__":
    # Example usage
    from knowledge_store import KnowledgeStore
    from step_definition_generator import StepDefinitionGenerator
    
    store = KnowledgeStore()
    step_gen = StepDefinitionGenerator("your-openai-api-key", store)
    agent = TestExecutionAgent("your-openai-api-key", store, step_gen)
    
    print("Test Execution Agent initialized")
    print("Use execute_tests() to run tests with intelligent error handling")