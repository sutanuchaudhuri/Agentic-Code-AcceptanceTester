"""
Knowledge Persistence System
Stores and manages repository analysis for reuse and incremental updates
"""

import json
import sqlite3
import hashlib
import pickle
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import asdict

from enhanced_spring_scanner import ControllerClass, ModelClass, SwaggerEndpoint


class KnowledgeStore:
    """Persistent storage for repository analysis and test generation knowledge"""
    
    def __init__(self, db_path: str = "knowledge_store.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the knowledge database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Repository analysis table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS repository_analysis (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_path TEXT UNIQUE NOT NULL,
                project_hash TEXT NOT NULL,
                analysis_data TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Controllers table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS controllers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                name TEXT NOT NULL,
                package TEXT,
                file_path TEXT,
                base_path TEXT,
                analysis_data TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES repository_analysis (id)
            )
        ''')
        
        # Models table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS models (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                name TEXT NOT NULL,
                package TEXT,
                file_path TEXT,
                fields_data TEXT,
                annotations_data TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES repository_analysis (id)
            )
        ''')
        
        # Endpoints table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS endpoints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                controller_id INTEGER,
                method_name TEXT NOT NULL,
                http_method TEXT NOT NULL,
                path TEXT NOT NULL,
                full_path TEXT NOT NULL,
                parameters_data TEXT,
                return_type TEXT,
                documentation TEXT,
                test_scenarios TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (controller_id) REFERENCES controllers (id)
            )
        ''')
        
        # Test scenarios table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS test_scenarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                endpoint_id INTEGER,
                scenario_type TEXT NOT NULL,
                scenario_name TEXT NOT NULL,
                gherkin_feature TEXT,
                step_definitions TEXT,
                test_data TEXT,
                expected_results TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (endpoint_id) REFERENCES endpoints (id)
            )
        ''')
        
        # AI analysis cache table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS ai_analysis_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content_hash TEXT UNIQUE NOT NULL,
                analysis_type TEXT NOT NULL,
                input_data TEXT NOT NULL,
                output_data TEXT NOT NULL,
                confidence_score REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Test execution results table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS test_execution_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                test_suite_name TEXT NOT NULL,
                execution_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                total_tests INTEGER,
                passed_tests INTEGER,
                failed_tests INTEGER,
                skipped_tests INTEGER,
                execution_duration REAL,
                results_data TEXT,
                FOREIGN KEY (project_id) REFERENCES repository_analysis (id)
            )
        ''')
        
        # Dependency analysis table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS dependency_analysis (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_path TEXT UNIQUE NOT NULL,
                project_hash TEXT NOT NULL,
                dependencies_data TEXT NOT NULL,
                spring_components_data TEXT,
                external_integrations_data TEXT,
                database_dependencies_data TEXT,
                mock_configurations_data TEXT,
                application_context_data TEXT,
                test_infrastructure_data TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Model analysis table for entities, beans, POJOs
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS model_analysis (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_path TEXT NOT NULL,
                model_name TEXT NOT NULL,
                class_name TEXT NOT NULL,
                package_name TEXT,
                model_type TEXT,
                annotations_data TEXT,
                fields_data TEXT NOT NULL,
                constructors_data TEXT,
                methods_data TEXT,
                relationships_data TEXT,
                validation_data TEXT,
                serialization_data TEXT,
                database_info_data TEXT,
                mock_configuration_data TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(project_path, class_name)
            )
        ''')
        
        # Field analysis table for detailed field information
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS field_analysis (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                model_id INTEGER,
                field_name TEXT NOT NULL,
                field_type TEXT NOT NULL,
                java_type TEXT NOT NULL,
                annotations_data TEXT,
                constraints_data TEXT,
                validation_rules_data TEXT,
                relationship_info_data TEXT,
                mock_strategy TEXT,
                is_primary_key BOOLEAN DEFAULT 0,
                is_foreign_key BOOLEAN DEFAULT 0,
                is_nullable BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (model_id) REFERENCES model_analysis (id)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def store_repository_analysis(self, project_path: str, analysis_data: Dict) -> int:
        """Store complete repository analysis"""
        project_hash = self._calculate_project_hash(project_path)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Check if project already exists
        cursor.execute(
            "SELECT id FROM repository_analysis WHERE project_path = ?",
            (project_path,)
        )
        existing = cursor.fetchone()
        
        if existing:
            # Update existing analysis
            cursor.execute(
                "UPDATE repository_analysis SET project_hash = ?, analysis_data = ?, updated_at = ? WHERE id = ?",
                (project_hash, json.dumps(analysis_data), datetime.now(), existing[0])
            )
            project_id = existing[0]
        else:
            # Insert new analysis
            cursor.execute(
                "INSERT INTO repository_analysis (project_path, project_hash, analysis_data) VALUES (?, ?, ?)",
                (project_path, project_hash, json.dumps(analysis_data))
            )
            project_id = cursor.lastrowid
        
        conn.commit()
        
        # Store detailed components
        self._store_controllers(cursor, project_id, analysis_data.get('controllers', []))
        self._store_models(cursor, project_id, analysis_data.get('models', []))
        
        conn.commit()
        conn.close()
        
        return project_id
    
    def get_repository_analysis(self, project_path: str) -> Optional[Dict]:
        """Retrieve repository analysis if exists and is current"""
        current_hash = self._calculate_project_hash(project_path)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT analysis_data, project_hash FROM repository_analysis WHERE project_path = ?",
            (project_path,)
        )
        result = cursor.fetchone()
        conn.close()
        
        if result and result[1] == current_hash:
            return json.loads(result[0])
        
        return None
    
    def store_ai_analysis(self, content: str, analysis_type: str, 
                         input_data: Dict, output_data: Dict, 
                         confidence_score: float = 0.0) -> None:
        """Store AI analysis results for caching"""
        content_hash = hashlib.md5(f"{content}:{analysis_type}".encode()).hexdigest()
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            """INSERT OR REPLACE INTO ai_analysis_cache 
               (content_hash, analysis_type, input_data, output_data, confidence_score)
               VALUES (?, ?, ?, ?, ?)""",
            (content_hash, analysis_type, json.dumps(input_data), 
             json.dumps(output_data), confidence_score)
        )
        
        conn.commit()
        conn.close()
    
    def get_ai_analysis(self, content: str, analysis_type: str) -> Optional[Dict]:
        """Retrieve cached AI analysis"""
        content_hash = hashlib.md5(f"{content}:{analysis_type}".encode()).hexdigest()
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT output_data, confidence_score FROM ai_analysis_cache WHERE content_hash = ? AND analysis_type = ?",
            (content_hash, analysis_type)
        )
        result = cursor.fetchone()
        conn.close()
        
        if result:
            return {
                'analysis': json.loads(result[0]),
                'confidence_score': result[1]
            }
        
        return None
    
    def store_test_scenarios(self, endpoint_id: int, scenarios: List[Dict]) -> None:
        """Store generated test scenarios"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        for scenario in scenarios:
            cursor.execute(
                """INSERT INTO test_scenarios 
                   (endpoint_id, scenario_type, scenario_name, gherkin_feature, 
                    step_definitions, test_data, expected_results)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (endpoint_id, scenario.get('type', ''), scenario.get('name', ''),
                 scenario.get('gherkin', ''), scenario.get('step_definitions', ''),
                 json.dumps(scenario.get('test_data', {})),
                 json.dumps(scenario.get('expected_results', {})))
            )
        
        conn.commit()
        conn.close()
    
    def get_test_scenarios(self, endpoint_id: int) -> List[Dict]:
        """Retrieve test scenarios for an endpoint"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            """SELECT scenario_type, scenario_name, gherkin_feature, 
                      step_definitions, test_data, expected_results
               FROM test_scenarios WHERE endpoint_id = ?""",
            (endpoint_id,)
        )
        results = cursor.fetchall()
        conn.close()
        
        scenarios = []
        for result in results:
            scenarios.append({
                'type': result[0],
                'name': result[1],
                'gherkin': result[2],
                'step_definitions': result[3],
                'test_data': json.loads(result[4]),
                'expected_results': json.loads(result[5])
            })
        
        return scenarios
    
    def store_test_execution_results(self, project_id: int, test_suite_name: str,
                                   results: Dict) -> None:
        """Store test execution results"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            """INSERT INTO test_execution_results 
               (project_id, test_suite_name, total_tests, passed_tests, 
                failed_tests, skipped_tests, execution_duration, results_data)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (project_id, test_suite_name, results.get('total_tests', 0),
             results.get('passed_tests', 0), results.get('failed_tests', 0),
             results.get('skipped_tests', 0), results.get('execution_duration', 0.0),
             json.dumps(results))
        )
        
        conn.commit()
        conn.close()
    
    def get_test_execution_history(self, project_id: int, limit: int = 10) -> List[Dict]:
        """Get test execution history"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            """SELECT test_suite_name, execution_time, total_tests, passed_tests,
                      failed_tests, skipped_tests, execution_duration, results_data
               FROM test_execution_results 
               WHERE project_id = ? 
               ORDER BY execution_time DESC 
               LIMIT ?""",
            (project_id, limit)
        )
        results = cursor.fetchall()
        conn.close()
        
        history = []
        for result in results:
            history.append({
                'test_suite_name': result[0],
                'execution_time': result[1],
                'total_tests': result[2],
                'passed_tests': result[3],
                'failed_tests': result[4],
                'skipped_tests': result[5],
                'execution_duration': result[6],
                'results_data': json.loads(result[7])
            })
        
        return history
    
    def get_project_statistics(self, project_id: int) -> Dict:
        """Get comprehensive project statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get controller count
        cursor.execute("SELECT COUNT(*) FROM controllers WHERE project_id = ?", (project_id,))
        controller_count = cursor.fetchone()[0]
        
        # Get model count
        cursor.execute("SELECT COUNT(*) FROM models WHERE project_id = ?", (project_id,))
        model_count = cursor.fetchone()[0]
        
        # Get endpoint count
        cursor.execute(
            """SELECT COUNT(*) FROM endpoints e 
               JOIN controllers c ON e.controller_id = c.id 
               WHERE c.project_id = ?""", 
            (project_id,)
        )
        endpoint_count = cursor.fetchone()[0]
        
        # Get test scenario count
        cursor.execute(
            """SELECT COUNT(*) FROM test_scenarios ts
               JOIN endpoints e ON ts.endpoint_id = e.id
               JOIN controllers c ON e.controller_id = c.id
               WHERE c.project_id = ?""",
            (project_id,)
        )
        scenario_count = cursor.fetchone()[0]
        
        # Get latest test results
        cursor.execute(
            """SELECT passed_tests, failed_tests, total_tests
               FROM test_execution_results
               WHERE project_id = ?
               ORDER BY execution_time DESC
               LIMIT 1""",
            (project_id,)
        )
        latest_test = cursor.fetchone()
        
        conn.close()
        
        stats = {
            'controller_count': controller_count,
            'model_count': model_count,
            'endpoint_count': endpoint_count,
            'scenario_count': scenario_count,
            'latest_test_results': None
        }
        
        if latest_test:
            stats['latest_test_results'] = {
                'passed': latest_test[0],
                'failed': latest_test[1],
                'total': latest_test[2],
                'success_rate': (latest_test[0] / latest_test[2] * 100) if latest_test[2] > 0 else 0
            }
        
        return stats
    
    def clean_old_cache(self, days_old: int = 30) -> int:
        """Clean old AI analysis cache entries"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            "DELETE FROM ai_analysis_cache WHERE created_at < datetime('now', '-{} days')".format(days_old)
        )
        deleted_count = cursor.rowcount
        
        conn.commit()
        conn.close()
        
        return deleted_count
    
    def export_knowledge(self, project_path: str, export_path: str) -> bool:
        """Export project knowledge to JSON file"""
        try:
            analysis = self.get_repository_analysis(project_path)
            if not analysis:
                return False
            
            # Get additional data
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute(
                "SELECT id FROM repository_analysis WHERE project_path = ?",
                (project_path,)
            )
            project_id = cursor.fetchone()[0]
            
            stats = self.get_project_statistics(project_id)
            history = self.get_test_execution_history(project_id)
            
            conn.close()
            
            export_data = {
                'project_path': project_path,
                'analysis': analysis,
                'statistics': stats,
                'test_history': history,
                'export_timestamp': datetime.now().isoformat()
            }
            
            with open(export_path, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, default=str)
            
            return True
            
        except Exception as e:
            print(f"Export failed: {e}")
            return False
    
    def import_knowledge(self, import_path: str) -> bool:
        """Import project knowledge from JSON file"""
        try:
            with open(import_path, 'r', encoding='utf-8') as f:
                import_data = json.load(f)
            
            project_path = import_data['project_path']
            analysis = import_data['analysis']
            
            self.store_repository_analysis(project_path, analysis)
            
            return True
            
        except Exception as e:
            print(f"Import failed: {e}")
            return False
    
    def _calculate_project_hash(self, project_path: str) -> str:
        """Calculate hash of project files for change detection"""
        hash_md5 = hashlib.md5()
        
        project_root = Path(project_path)
        if not project_root.exists():
            return ""
        
        # Hash Java files and build files
        file_patterns = ['**/*.java', '**/pom.xml', '**/build.gradle']
        
        files_to_hash = []
        for pattern in file_patterns:
            files_to_hash.extend(project_root.glob(pattern))
        
        # Sort files for consistent hashing
        files_to_hash.sort(key=lambda x: str(x))
        
        for file_path in files_to_hash:
            try:
                with open(file_path, 'rb') as f:
                    hash_md5.update(f.read())
            except Exception:
                continue  # Skip files that can't be read
        
        return hash_md5.hexdigest()
    
    def _store_controllers(self, cursor, project_id: int, controllers: List[Dict]) -> None:
        """Store controller information"""
        # Clear existing controllers for this project
        cursor.execute("DELETE FROM controllers WHERE project_id = ?", (project_id,))
        
        for controller_data in controllers:
            cursor.execute(
                """INSERT INTO controllers 
                   (project_id, name, package, file_path, base_path, analysis_data)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (project_id, controller_data.get('name', ''),
                 controller_data.get('package', ''), controller_data.get('file_path', ''),
                 controller_data.get('base_path', ''), json.dumps(controller_data))
            )
            
            controller_id = cursor.lastrowid
            
            # Store endpoints for this controller
            endpoints = controller_data.get('endpoints', [])
            self._store_endpoints(cursor, controller_id, endpoints)
    
    def _store_models(self, cursor, project_id: int, models: List[Dict]) -> None:
        """Store model information"""
        # Clear existing models for this project
        cursor.execute("DELETE FROM models WHERE project_id = ?", (project_id,))
        
        for model_data in models:
            cursor.execute(
                """INSERT INTO models 
                   (project_id, name, package, file_path, fields_data, annotations_data)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (project_id, model_data.get('name', ''),
                 model_data.get('package', ''), model_data.get('file_path', ''),
                 json.dumps(model_data.get('fields', [])),
                 json.dumps(model_data.get('annotations', [])))
            )
    
    def _store_endpoints(self, cursor, controller_id: int, endpoints: List[Dict]) -> None:
        """Store endpoint information"""
        for endpoint_data in endpoints:
            cursor.execute(
                """INSERT INTO endpoints 
                   (controller_id, method_name, http_method, path, full_path,
                    parameters_data, return_type, documentation)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (controller_id, endpoint_data.get('method_name', ''),
                 endpoint_data.get('http_method', ''), endpoint_data.get('path', ''),
                 endpoint_data.get('full_path', ''), 
                 json.dumps(endpoint_data.get('parameters', [])),
                 endpoint_data.get('return_type', ''), 
                 json.dumps(endpoint_data.get('documentation', {})))
            )
    
    def store_dependency_analysis(self, project_path: str, analysis_data: Dict) -> int:
        """
        Store complete dependency analysis results
        
        Args:
            project_path: Path to the analyzed project
            analysis_data: Complete dependency analysis results
            
        Returns:
            int: ID of the stored analysis
        """
        project_hash = self._calculate_project_hash(project_path)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Insert or update dependency analysis
            cursor.execute(
                """INSERT OR REPLACE INTO dependency_analysis 
                   (project_path, project_hash, dependencies_data, spring_components_data,
                    external_integrations_data, database_dependencies_data,
                    mock_configurations_data, application_context_data,
                    test_infrastructure_data, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (project_path, project_hash,
                 json.dumps(analysis_data.get('dependencies', [])),
                 json.dumps(analysis_data.get('spring_components', [])),
                 json.dumps(analysis_data.get('external_integrations', [])),
                 json.dumps(analysis_data.get('database_dependencies', [])),
                 json.dumps(analysis_data.get('mock_configurations', [])),
                 json.dumps(analysis_data.get('application_context', {})),
                 json.dumps(analysis_data.get('test_infrastructure_needed', [])),
                 datetime.now().isoformat())
            )
            
            analysis_id = cursor.lastrowid
            conn.commit()
            
            print(f"✅ Stored dependency analysis for project: {project_path}")
            return analysis_id
            
        except Exception as e:
            conn.rollback()
            print(f"❌ Error storing dependency analysis: {e}")
            raise
        finally:
            conn.close()
    
    def get_dependency_analysis(self, project_path: str) -> Optional[Dict]:
        """
        Retrieve dependency analysis for a project
        
        Args:
            project_path: Path to the project
            
        Returns:
            Dict or None: Dependency analysis data if found
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                """SELECT dependencies_data, spring_components_data, external_integrations_data,
                         database_dependencies_data, mock_configurations_data,
                         application_context_data, test_infrastructure_data, updated_at
                   FROM dependency_analysis WHERE project_path = ?""",
                (project_path,)
            )
            
            result = cursor.fetchone()
            if result:
                return {
                    'dependencies': json.loads(result[0]),
                    'spring_components': json.loads(result[1]),
                    'external_integrations': json.loads(result[2]),
                    'database_dependencies': json.loads(result[3]),
                    'mock_configurations': json.loads(result[4]),
                    'application_context': json.loads(result[5]),
                    'test_infrastructure_needed': json.loads(result[6]),
                    'updated_at': result[7]
                }
            
            return None
            
        except Exception as e:
            print(f"❌ Error retrieving dependency analysis: {e}")
            return None
        finally:
            conn.close()
    
    def get_all_dependency_analyses(self) -> List[Dict]:
        """
        Get all stored dependency analyses
        
        Returns:
            List[Dict]: List of all dependency analyses
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                """SELECT project_path, dependencies_data, spring_components_data,
                         external_integrations_data, database_dependencies_data,
                         mock_configurations_data, application_context_data,
                         test_infrastructure_data, created_at, updated_at
                   FROM dependency_analysis ORDER BY updated_at DESC"""
            )
            
            results = []
            for row in cursor.fetchall():
                results.append({
                    'project_path': row[0],
                    'dependencies': json.loads(row[1]),
                    'spring_components': json.loads(row[2]),
                    'external_integrations': json.loads(row[3]),
                    'database_dependencies': json.loads(row[4]),
                    'mock_configurations': json.loads(row[5]),
                    'application_context': json.loads(row[6]),
                    'test_infrastructure_needed': json.loads(row[7]),
                    'created_at': row[8],
                    'updated_at': row[9]
                })
            
            return results
            
        except Exception as e:
            print(f"❌ Error retrieving dependency analyses: {e}")
            return []
        finally:
            conn.close()
    
    def update_mock_configuration(self, project_path: str, mock_name: str, mock_data: Dict) -> bool:
        """
        Update a specific mock configuration
        
        Args:
            project_path: Path to the project
            mock_name: Name of the mock to update
            mock_data: Updated mock configuration data
            
        Returns:
            bool: True if successful, False otherwise
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Get current analysis
            analysis = self.get_dependency_analysis(project_path)
            if not analysis:
                return False
            
            # Update the specific mock configuration
            mock_configs = analysis.get('mock_configurations', [])
            updated = False
            
            for i, mock_config in enumerate(mock_configs):
                if mock_config.get('dependency_name') == mock_name:
                    mock_configs[i].update(mock_data)
                    updated = True
                    break
            
            if not updated:
                # Add new mock configuration
                mock_configs.append(mock_data)
            
            # Store updated analysis
            cursor.execute(
                """UPDATE dependency_analysis 
                   SET mock_configurations_data = ?, updated_at = ?
                   WHERE project_path = ?""",
                (json.dumps(mock_configs), datetime.now().isoformat(), project_path)
            )
            
            conn.commit()
            return True
            
        except Exception as e:
            conn.rollback()
            print(f"❌ Error updating mock configuration: {e}")
            return False
        finally:
            conn.close()
    
    def store_model_analysis(self, project_path: str, models_analysis: Dict[str, Any]) -> bool:
        """
        Store comprehensive model analysis including entities, beans, POJOs
        
        Args:
            project_path: Path to the analyzed project
            models_analysis: Complete model analysis results
            
        Returns:
            bool: True if successful, False otherwise
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Store all entities
            for entity in models_analysis.get('entities', []):
                model_id = self._store_single_model(cursor, project_path, entity)
                if model_id:
                    self._store_model_fields(cursor, model_id, entity.fields)
            
            # Store all beans and POJOs
            for bean_pojo in models_analysis.get('beans_pojos', []):
                model_id = self._store_single_model(cursor, project_path, bean_pojo)
                if model_id:
                    self._store_model_fields(cursor, model_id, bean_pojo.fields)
            
            conn.commit()
            
            print(f"✅ Stored model analysis for project: {project_path}")
            print(f"   📋 Entities: {len(models_analysis.get('entities', []))}")
            print(f"   🫘 Beans/POJOs: {len(models_analysis.get('beans_pojos', []))}")
            
            return True
            
        except Exception as e:
            conn.rollback()
            print(f"❌ Error storing model analysis: {e}")
            return False
        finally:
            conn.close()
    
    def _store_single_model(self, cursor, project_path: str, model) -> Optional[int]:
        """Store a single model/entity/bean/POJO"""
        
        try:
            cursor.execute(
                """INSERT OR REPLACE INTO model_analysis 
                   (project_path, model_name, class_name, package_name, model_type,
                    annotations_data, fields_data, constructors_data, methods_data,
                    relationships_data, validation_data, serialization_data,
                    database_info_data, mock_configuration_data, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (project_path, model.name, model.class_name, model.package_name,
                 model.model_type, json.dumps(model.annotations),
                 json.dumps([asdict(field) for field in model.fields]),
                 json.dumps(model.constructors), json.dumps(model.methods),
                 json.dumps(model.relationships), json.dumps(model.validation_groups),
                 json.dumps(model.serialization_info), json.dumps(model.database_info),
                 json.dumps(model.mock_configuration), datetime.now().isoformat())
            )
            
            return cursor.lastrowid
            
        except Exception as e:
            print(f"❌ Error storing model {model.class_name}: {e}")
            return None
    
    def _store_model_fields(self, cursor, model_id: int, fields: List) -> None:
        """Store detailed field information for a model"""
        
        # First, delete existing fields for this model
        cursor.execute("DELETE FROM field_analysis WHERE model_id = ?", (model_id,))
        
        # Insert new field data
        for field in fields:
            try:
                cursor.execute(
                    """INSERT INTO field_analysis 
                       (model_id, field_name, field_type, java_type, annotations_data,
                        constraints_data, validation_rules_data, relationship_info_data,
                        mock_strategy, is_primary_key, is_foreign_key, is_nullable)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (model_id, field.name, field.type, field.java_type,
                     json.dumps(field.annotations), json.dumps(field.constraints),
                     json.dumps(field.validation_rules),
                     json.dumps({
                         'relationship_type': field.relationship_type,
                         'relationship_target': field.relationship_target
                     }),
                     field.mock_strategy, field.is_primary_key,
                     field.is_foreign_key, field.is_nullable)
                )
                
            except Exception as e:
                print(f"❌ Error storing field {field.name}: {e}")
    
    def get_model_analysis(self, project_path: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve model analysis for a project
        
        Args:
            project_path: Path to the project
            
        Returns:
            Dict or None: Model analysis data if found
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Get all models for the project
            cursor.execute(
                """SELECT model_name, class_name, package_name, model_type,
                         annotations_data, fields_data, constructors_data, methods_data,
                         relationships_data, validation_data, serialization_data,
                         database_info_data, mock_configuration_data, updated_at
                   FROM model_analysis WHERE project_path = ?
                   ORDER BY model_type, class_name""",
                (project_path,)
            )
            
            models = []
            for row in cursor.fetchall():
                model_data = {
                    'model_name': row[0],
                    'class_name': row[1],
                    'package_name': row[2],
                    'model_type': row[3],
                    'annotations': json.loads(row[4]),
                    'fields': json.loads(row[5]),
                    'constructors': json.loads(row[6]),
                    'methods': json.loads(row[7]),
                    'relationships': json.loads(row[8]),
                    'validation_groups': json.loads(row[9]),
                    'serialization_info': json.loads(row[10]),
                    'database_info': json.loads(row[11]),
                    'mock_configuration': json.loads(row[12]),
                    'updated_at': row[13]
                }
                models.append(model_data)
            
            # Get field analysis summary
            cursor.execute(
                """SELECT ma.class_name, fa.field_name, fa.field_type, fa.mock_strategy,
                         fa.is_primary_key, fa.is_foreign_key, fa.validation_rules_data
                   FROM model_analysis ma
                   JOIN field_analysis fa ON ma.id = fa.model_id
                   WHERE ma.project_path = ?
                   ORDER BY ma.class_name, fa.field_name""",
                (project_path,)
            )
            
            field_summary = {}
            for row in cursor.fetchall():
                class_name = row[0]
                if class_name not in field_summary:
                    field_summary[class_name] = []
                
                field_summary[class_name].append({
                    'field_name': row[1],
                    'field_type': row[2],
                    'mock_strategy': row[3],
                    'is_primary_key': bool(row[4]),
                    'is_foreign_key': bool(row[5]),
                    'validation_rules': json.loads(row[6]) if row[6] else []
                })
            
            return {
                'models': models,
                'field_summary': field_summary,
                'total_models': len(models),
                'entities': [m for m in models if 'Entity' in m['model_type']],
                'beans_pojos': [m for m in models if 'Entity' not in m['model_type']]
            }
            
        except Exception as e:
            print(f"❌ Error retrieving model analysis: {e}")
            return None
        finally:
            conn.close()
    
    def get_model_mock_strategies(self, project_path: str) -> Dict[str, Dict[str, str]]:
        """
        Get mock strategies for all models and fields
        
        Args:
            project_path: Path to the project
            
        Returns:
            Dict: Mock strategies organized by model and field
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                """SELECT ma.class_name, fa.field_name, fa.mock_strategy, fa.field_type
                   FROM model_analysis ma
                   JOIN field_analysis fa ON ma.id = fa.model_id
                   WHERE ma.project_path = ?
                   ORDER BY ma.class_name, fa.field_name""",
                (project_path,)
            )
            
            mock_strategies = {}
            for row in cursor.fetchall():
                class_name = row[0]
                field_name = row[1]
                mock_strategy = row[2]
                field_type = row[3]
                
                if class_name not in mock_strategies:
                    mock_strategies[class_name] = {}
                
                mock_strategies[class_name][field_name] = {
                    'strategy': mock_strategy,
                    'type': field_type
                }
            
            return mock_strategies
            
        except Exception as e:
            print(f"❌ Error retrieving mock strategies: {e}")
            return {}
        finally:
            conn.close()
    
    def get_model_relationships(self, project_path: str) -> List[Dict[str, Any]]:
        """
        Get all model relationships for the project
        
        Args:
            project_path: Path to the project
            
        Returns:
            List: All relationships between models
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                """SELECT ma.class_name, fa.field_name, fa.relationship_info_data
                   FROM model_analysis ma
                   JOIN field_analysis fa ON ma.id = fa.model_id
                   WHERE ma.project_path = ? AND fa.relationship_info_data != '{}'
                   ORDER BY ma.class_name""",
                (project_path,)
            )
            
            relationships = []
            for row in cursor.fetchall():
                class_name = row[0]
                field_name = row[1]
                relationship_info = json.loads(row[2])
                
                if relationship_info.get('relationship_type'):
                    relationships.append({
                        'source_class': class_name,
                        'source_field': field_name,
                        'relationship_type': relationship_info['relationship_type'],
                        'target_class': relationship_info['relationship_target']
                    })
            
            return relationships
            
        except Exception as e:
            print(f"❌ Error retrieving relationships: {e}")
            return []
        finally:
            conn.close()


if __name__ == "__main__":
    # Example usage
    store = KnowledgeStore()
    print("Knowledge store initialized")
    
    # Example: Store and retrieve analysis
    analysis_data = {
        'controllers': [],
        'models': [],
        'endpoints': []
    }
    
    project_id = store.store_repository_analysis("/example/project", analysis_data)
    retrieved = store.get_repository_analysis("/example/project")
    
    print(f"Stored and retrieved analysis for project ID: {project_id}")