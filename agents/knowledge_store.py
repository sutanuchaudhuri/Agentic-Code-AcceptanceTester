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