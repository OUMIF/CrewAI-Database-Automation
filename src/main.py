#!/usr/bin/env python3
"""
CrewAI Oracle Administration Helper
Analyse des cahiers des charges PDF avec un lecteur local.
"""

import os
import sys
from pathlib import Path
import yaml
import requests
import fitz  # PyMuPDF
import PyPDF2
from crewai import Agent, Task, Crew, Process
from crewai.llm import LLM
from crewai.tools import BaseTool # <-- THIS IS THE FIX

# ETAPE 1: Définition de notre outil de lecture PDF local
class LocalPDFReaderTool(BaseTool):
    name: str = "Local PDF Reader"
    description: str = "Reads the entire content of a local PDF file specified by its file path."

    def _run(self, file_path: str) -> str:
        """Lit et retourne le contenu complet d'un fichier PDF."""
        if not Path(file_path).exists():
            return f"Error: File not found at {file_path}"
        try:
            doc = fitz.open(file_path)
            text = "".join(page.get_text() for page in doc)
            doc.close()
            if text.strip():
                return text
            raise Exception("PyMuPDF returned empty text.")
        except Exception as e:
            print(f"PyMuPDF failed, trying PyPDF2. Reason: {e}")
            try:
                text = ""
                with open(file_path, "rb") as f:
                    reader = PyPDF2.PdfReader(f)
                    for page in reader.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text
                return text if text.strip() else f"Could not extract text from {file_path}."
            except Exception as e_pypdf:
                return f"Error reading PDF with both methods: {e_pypdf}"

# Classe principale de l'assistant
class OracleAnalysisAssistant:
    def __init__(self):
        self.agents = {}
        self.tasks = {}
        self.crew = None
        self.check_ollama()
        self.setup_llm()
        self.load_configurations()
        
    def check_ollama(self):
        try:
            requests.get("http://localhost:11434/api/version", timeout=5)
            print("✅ Ollama est accessible")
        except requests.exceptions.RequestException:
            print("❌ Impossible de se connecter à Ollama.")
            sys.exit(1)
            
    def setup_llm(self):
        self.ollama_llm = LLM(model="ollama/llama3.1:8b", base_url="http://localhost:11434")
        print("✅ LLM Ollama configuré")
        
    def load_configurations(self):
        try:
            with open('config/agents.yaml', 'r', encoding='utf-8') as f:
                self.agents_config = yaml.safe_load(f)
            with open('config/tasks.yaml', 'r', encoding='utf-8') as f:
                self.tasks_config = yaml.safe_load(f)
            print("✅ Configurations chargées avec succès")
        except FileNotFoundError as e:
            print(f"❌ Erreur: Fichier de configuration manquant - {e}")
            sys.exit(1)
            
    def run_analysis(self, pdf_path: str):
        print(f"🚀 Lancement de l'analyse du PDF par l'agent : {pdf_path}")

        # Utiliser notre outil local
        pdf_reader_tool = LocalPDFReaderTool()

        # Création de l'agent analyste avec l'outil local
        cahier_config = self.agents_config['cahier_charge_analyst']
        analyst_agent = Agent(
            role=cahier_config['role'],
            goal=cahier_config['goal'],
            backstory=cahier_config['backstory'],
            verbose=True,
            allow_delegation=False,
            tools=[pdf_reader_tool],
            llm=self.ollama_llm
        )

        # Création de la tâche d'analyse
        analyze_config = self.tasks_config['analyze_cahier_charge']
        analysis_task = Task(
            description=f"Utilise l'outil 'Local PDF Reader' avec le chemin de fichier '{pdf_path}' pour lire l'intégralité du contenu du document. Ensuite, analyse ce contenu pour produire le rapport attendu.",
            expected_output=analyze_config['expected_output'],
            agent=analyst_agent
        )
        
        # Configuration de la Crew
        self.crew = Crew(
            agents=[analyst_agent],
            tasks=[analysis_task],
            process=Process.sequential,
            verbose=True
        )

        # Démarrage de la mission
        result = self.crew.kickoff()
        
        self.save_results(result, pdf_path)
        return result

    def save_results(self, result, pdf_path):
        output_dir = Path("output")
        output_dir.mkdir(exist_ok=True)
        pdf_name = Path(pdf_path).stem
        output_file = output_dir / f"analyse_rapport_{pdf_name}.md"
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(f"# Rapport d'Analyse du Document : {pdf_path}\n\n---\n\n{result}")
            print(f"📄 Résultats sauvegardés dans : {output_file}")
        except Exception as e:
            print(f"⚠️ Impossible de sauvegarder les résultats : {e}")

def main():
    print("🔹 Assistant d'Analyse de PDF avec Lecteur Local 🔹")
    print("=" * 50)
    
    if len(sys.argv) < 2:
        print("Usage: python main.py <chemin_vers_le_pdf>")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    
    if not Path(pdf_path).exists():
        print(f"❌ Erreur : Le fichier {pdf_path} n'a pas été trouvé.")
        sys.exit(1)

    try:
        assistant = OracleAnalysisAssistant()
        result = assistant.run_analysis(pdf_path)
        
        if result:
            print("\n🎉 Mission accomplie ! Consultez le dossier 'output'.")
        else:
            print("\n❌ L'analyse n'a pas pu être menée à bien.")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Une erreur inattendue est survenue : {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()