"""
Compilation Validator Module
Validates that the minimal project can compile successfully
"""

import subprocess
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import tempfile
import re


class CompilationValidator:
    """Validates Java project compilation"""
    
    def __init__(self):
        self.java_home = self._find_java_home()
        self.maven_home = self._find_maven_home()
        self.gradle_home = self._find_gradle_home()
    
    def validate_project_compilation(self, project_path: str) -> Dict:
        """
        Validate that the project compiles successfully
        
        Args:
            project_path: Path to the project to validate
            
        Returns:
            Dictionary containing compilation results
        """
        project_root = Path(project_path)
        
        if not project_root.exists():
            return {
                'success': False,
                'error': f"Project path does not exist: {project_path}",
                'build_tool': None
            }
        
        # Detect build tool and validate
        if (project_root / "pom.xml").exists():
            return self._validate_maven_project(project_root)
        elif (project_root / "build.gradle").exists():
            return self._validate_gradle_project(project_root)
        else:
            return self._validate_plain_java_project(project_root)
    
    def _validate_maven_project(self, project_root: Path) -> Dict:
        """Validate Maven project compilation"""
        
        if not self.maven_home and not self._command_exists("mvn"):
            return {
                'success': False,
                'error': "Maven not found. Please install Maven or set MAVEN_HOME",
                'build_tool': 'maven'
            }
        
        try:
            # Use wrapper if available, otherwise use system maven
            maven_cmd = self._get_maven_command(project_root)
            
            # Clean and compile
            result = self._run_command(
                [maven_cmd, "clean", "compile"], 
                cwd=project_root,
                timeout=300  # 5 minutes timeout
            )
            
            compilation_success = result['returncode'] == 0
            
            # Parse Maven output for detailed errors
            errors = self._parse_maven_errors(result['stdout'] + result['stderr'])
            
            return {
                'success': compilation_success,
                'build_tool': 'maven',
                'command': f"{maven_cmd} clean compile",
                'returncode': result['returncode'],
                'stdout': result['stdout'],
                'stderr': result['stderr'],
                'errors': errors,
                'duration': result.get('duration', 0)
            }
            
        except Exception as e:
            return {
                'success': False,
                'build_tool': 'maven',
                'error': f"Maven compilation failed: {str(e)}"
            }
    
    def _validate_gradle_project(self, project_root: Path) -> Dict:
        """Validate Gradle project compilation"""
        
        if not self.gradle_home and not self._command_exists("gradle"):
            return {
                'success': False,
                'error': "Gradle not found. Please install Gradle or set GRADLE_HOME",
                'build_tool': 'gradle'
            }
        
        try:
            # Use wrapper if available, otherwise use system gradle
            gradle_cmd = self._get_gradle_command(project_root)
            
            # Clean and compile
            result = self._run_command(
                [gradle_cmd, "clean", "compileJava"], 
                cwd=project_root,
                timeout=300  # 5 minutes timeout
            )
            
            compilation_success = result['returncode'] == 0
            
            # Parse Gradle output for detailed errors
            errors = self._parse_gradle_errors(result['stdout'] + result['stderr'])
            
            return {
                'success': compilation_success,
                'build_tool': 'gradle',
                'command': f"{gradle_cmd} clean compileJava",
                'returncode': result['returncode'],
                'stdout': result['stdout'],
                'stderr': result['stderr'],
                'errors': errors,
                'duration': result.get('duration', 0)
            }
            
        except Exception as e:
            return {
                'success': False,
                'build_tool': 'gradle',
                'error': f"Gradle compilation failed: {str(e)}"
            }
    
    def _validate_plain_java_project(self, project_root: Path) -> Dict:
        """Validate plain Java project using javac"""
        
        if not self.java_home and not self._command_exists("javac"):
            return {
                'success': False,
                'error': "Java compiler not found. Please install JDK or set JAVA_HOME",
                'build_tool': 'javac'
            }
        
        try:
            # Find all Java files
            java_files = list(project_root.rglob("*.java"))
            
            if not java_files:
                return {
                    'success': False,
                    'error': "No Java files found in the project",
                    'build_tool': 'javac'
                }
            
            # Create temporary directory for compiled classes
            with tempfile.TemporaryDirectory() as temp_dir:
                # Prepare classpath (look for any JAR files)
                classpath = self._build_classpath(project_root)
                
                # Compile command
                javac_cmd = "javac"
                if self.java_home:
                    javac_cmd = str(Path(self.java_home) / "bin" / "javac")
                
                compile_args = [javac_cmd, "-d", temp_dir]
                if classpath:
                    compile_args.extend(["-cp", classpath])
                
                compile_args.extend([str(f) for f in java_files])
                
                result = self._run_command(compile_args, cwd=project_root, timeout=120)
                
                compilation_success = result['returncode'] == 0
                
                # Parse javac errors
                errors = self._parse_javac_errors(result['stderr'])
                
                return {
                    'success': compilation_success,
                    'build_tool': 'javac',
                    'command': ' '.join(compile_args),
                    'returncode': result['returncode'],
                    'stdout': result['stdout'],
                    'stderr': result['stderr'],
                    'errors': errors,
                    'files_compiled': len(java_files),
                    'duration': result.get('duration', 0)
                }
                
        except Exception as e:
            return {
                'success': False,
                'build_tool': 'javac',
                'error': f"Java compilation failed: {str(e)}"
            }
    
    def fix_common_compilation_issues(self, project_path: str, compilation_result: Dict) -> Dict:
        """
        Attempt to fix common compilation issues
        
        Args:
            project_path: Path to the project
            compilation_result: Result from previous compilation attempt
            
        Returns:
            Dictionary containing fix results
        """
        if compilation_result.get('success', False):
            return {'fixes_applied': [], 'message': 'No fixes needed - compilation successful'}
        
        fixes_applied = []
        project_root = Path(project_path)
        
        # Fix 1: Add missing imports
        missing_imports = self._detect_missing_imports(compilation_result.get('errors', []))
        if missing_imports:
            self._add_missing_imports(project_root, missing_imports)
            fixes_applied.append(f"Added {len(missing_imports)} missing imports")
        
        # Fix 2: Create missing packages
        missing_packages = self._detect_missing_packages(compilation_result.get('errors', []))
        if missing_packages:
            self._create_missing_packages(project_root, missing_packages)
            fixes_applied.append(f"Created {len(missing_packages)} missing packages")
        
        # Fix 3: Fix basic syntax errors
        syntax_fixes = self._fix_basic_syntax_errors(project_root, compilation_result.get('errors', []))
        if syntax_fixes:
            fixes_applied.extend(syntax_fixes)
        
        return {
            'fixes_applied': fixes_applied,
            'message': f"Applied {len(fixes_applied)} fixes" if fixes_applied else "No automatic fixes available"
        }
    
    def _find_java_home(self) -> Optional[str]:
        """Find Java installation directory"""
        java_home = os.environ.get('JAVA_HOME')
        if java_home and Path(java_home).exists():
            return java_home
        
        # Try to find Java from java command
        try:
            result = subprocess.run(['java', '-XshowSettings:properties', '-version'], 
                                  capture_output=True, text=True, stderr=subprocess.STDOUT)
            for line in result.stdout.split('\n'):
                if 'java.home' in line:
                    java_home = line.split('=')[1].strip()
                    return java_home
        except Exception:
            pass
        
        return None
    
    def _find_maven_home(self) -> Optional[str]:
        """Find Maven installation directory"""
        maven_home = os.environ.get('MAVEN_HOME') or os.environ.get('M2_HOME')
        if maven_home and Path(maven_home).exists():
            return maven_home
        return None
    
    def _find_gradle_home(self) -> Optional[str]:
        """Find Gradle installation directory"""
        gradle_home = os.environ.get('GRADLE_HOME')
        if gradle_home and Path(gradle_home).exists():
            return gradle_home
        return None
    
    def _command_exists(self, command: str) -> bool:
        """Check if a command exists in PATH"""
        try:
            subprocess.run([command, '--version'], 
                         capture_output=True, check=False, timeout=10)
            return True
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False
    
    def _get_maven_command(self, project_root: Path) -> str:
        """Get Maven command (wrapper or system)"""
        mvnw = project_root / "mvnw"
        if mvnw.exists() and os.access(mvnw, os.X_OK):
            return str(mvnw)
        return "mvn"
    
    def _get_gradle_command(self, project_root: Path) -> str:
        """Get Gradle command (wrapper or system)"""
        gradlew = project_root / "gradlew"
        if gradlew.exists() and os.access(gradlew, os.X_OK):
            return str(gradlew)
        return "gradle"
    
    def _run_command(self, command: List[str], cwd: Path, timeout: int = 60) -> Dict:
        """Run a command and capture output"""
        import time
        
        start_time = time.time()
        
        try:
            result = subprocess.run(
                command,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            duration = time.time() - start_time
            
            return {
                'returncode': result.returncode,
                'stdout': result.stdout,
                'stderr': result.stderr,
                'duration': duration
            }
            
        except subprocess.TimeoutExpired:
            return {
                'returncode': -1,
                'stdout': '',
                'stderr': f'Command timed out after {timeout} seconds',
                'duration': timeout
            }
        except Exception as e:
            return {
                'returncode': -1,
                'stdout': '',
                'stderr': str(e),
                'duration': time.time() - start_time
            }
    
    def _build_classpath(self, project_root: Path) -> str:
        """Build classpath for plain Java compilation"""
        classpath_parts = []
        
        # Look for JAR files in lib directories
        for lib_dir in ['lib', 'libs', 'target/lib', 'build/libs']:
            lib_path = project_root / lib_dir
            if lib_path.exists():
                jar_files = list(lib_path.rglob("*.jar"))
                classpath_parts.extend([str(jar) for jar in jar_files])
        
        # Look for existing class files
        for classes_dir in ['target/classes', 'build/classes', 'classes']:
            classes_path = project_root / classes_dir
            if classes_path.exists():
                classpath_parts.append(str(classes_path))
        
        return os.pathsep.join(classpath_parts) if classpath_parts else ""
    
    def _parse_maven_errors(self, output: str) -> List[Dict]:
        """Parse Maven compilation errors"""
        errors = []
        error_pattern = r'\\[ERROR\\]\\s+([^:]+):\\[(\\d+),(\\d+)\\]\\s+(.+)'
        
        for match in re.finditer(error_pattern, output):
            errors.append({
                'file': match.group(1),
                'line': int(match.group(2)),
                'column': int(match.group(3)),
                'message': match.group(4).strip()
            })
        
        return errors
    
    def _parse_gradle_errors(self, output: str) -> List[Dict]:
        """Parse Gradle compilation errors"""
        errors = []
        error_pattern = r'([^:]+):(\\d+):\\s+error:\\s+(.+)'
        
        for match in re.finditer(error_pattern, output):
            errors.append({
                'file': match.group(1),
                'line': int(match.group(2)),
                'column': 0,
                'message': match.group(3).strip()
            })
        
        return errors
    
    def _parse_javac_errors(self, output: str) -> List[Dict]:
        """Parse javac compilation errors"""
        errors = []
        error_pattern = r'([^:]+):(\\d+):\\s+error:\\s+(.+)'
        
        for match in re.finditer(error_pattern, output):
            errors.append({
                'file': match.group(1),
                'line': int(match.group(2)),
                'column': 0,
                'message': match.group(3).strip()
            })
        
        return errors
    
    def _detect_missing_imports(self, errors: List[Dict]) -> List[str]:
        """Detect missing import statements from compilation errors"""
        missing_imports = []
        
        for error in errors:
            message = error.get('message', '')
            if 'cannot find symbol' in message.lower():
                # Extract class name that cannot be found
                symbol_match = re.search(r'symbol:\\s+class\\s+(\\w+)', message)
                if symbol_match:
                    class_name = symbol_match.group(1)
                    # Map to common imports
                    common_imports = {
                        'List': 'java.util.List',
                        'ArrayList': 'java.util.ArrayList',
                        'Map': 'java.util.Map',
                        'HashMap': 'java.util.HashMap',
                        'Set': 'java.util.Set',
                        'HashSet': 'java.util.HashSet'
                    }
                    if class_name in common_imports:
                        missing_imports.append(common_imports[class_name])
        
        return list(set(missing_imports))  # Remove duplicates
    
    def _detect_missing_packages(self, errors: List[Dict]) -> List[str]:
        """Detect missing package declarations"""
        # This is a simplified implementation
        # In practice, you'd analyze the directory structure vs package declarations
        return []
    
    def _add_missing_imports(self, project_root: Path, imports: List[str]) -> None:
        """Add missing import statements to Java files"""
        java_files = list(project_root.rglob("*.java"))
        
        for java_file in java_files:
            try:
                with open(java_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Check which imports are actually needed
                needed_imports = []
                for import_stmt in imports:
                    class_name = import_stmt.split('.')[-1]
                    if class_name in content and f'import {import_stmt}' not in content:
                        needed_imports.append(import_stmt)
                
                if needed_imports:
                    # Add imports after package declaration
                    package_match = re.search(r'package\\s+[^;]+;', content)
                    if package_match:
                        insert_pos = package_match.end()
                        import_lines = '\\n' + '\\n'.join(f'import {imp};' for imp in needed_imports) + '\\n'
                        content = content[:insert_pos] + import_lines + content[insert_pos:]
                    else:
                        # Add at the beginning
                        import_lines = '\\n'.join(f'import {imp};' for imp in needed_imports) + '\\n\\n'
                        content = import_lines + content
                    
                    with open(java_file, 'w', encoding='utf-8') as f:
                        f.write(content)
                        
            except Exception as e:
                print(f"Error adding imports to {java_file}: {e}")
    
    def _create_missing_packages(self, project_root: Path, packages: List[str]) -> None:
        """Create missing package directories"""
        for package in packages:
            package_path = project_root / "src" / "main" / "java" / package.replace('.', '/')
            package_path.mkdir(parents=True, exist_ok=True)
    
    def _fix_basic_syntax_errors(self, project_root: Path, errors: List[Dict]) -> List[str]:
        """Fix basic syntax errors"""
        fixes = []
        
        # This is a placeholder for basic syntax fixes
        # In practice, you'd implement specific fixes based on error patterns
        
        return fixes


if __name__ == "__main__":
    # Example usage
    validator = CompilationValidator()
    
    # Test compilation of a project
    project_path = "/path/to/java/project"
    result = validator.validate_project_compilation(project_path)
    
    print(f"Compilation successful: {result.get('success', False)}")
    if not result.get('success', False):
        print(f"Error: {result.get('error', 'Unknown error')}")
        
        # Try to fix issues
        fixes = validator.fix_common_compilation_issues(project_path, result)
        print(f"Fixes applied: {fixes.get('fixes_applied', [])}")