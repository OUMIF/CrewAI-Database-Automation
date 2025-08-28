#!/usr/bin/env python3
"""
CrewAI Oracle Administration Helper
Orchestrateur pour une équipe de 3 agents spécialisés.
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
from crewai.tools import BaseTool
from crewai_tools import SerperDevTool, WebsiteSearchTool, ScrapeWebsiteTool

# --- Outil personnalisé de lecture PDF local ---
class LocalPDFReaderTool(BaseTool):
    name: str = "Local PDF Reader"
    description: str = "Reads the entire content of a local PDF file specified by its file path."

    def _run(self, file_path: str) -> str:
        if not Path(file_path).exists():
            return f"Error: File not found at {file_path}"
        try:
            doc = fitz.open(file_path)
            text = "".join(page.get_text() for page in doc)
            doc.close()
            return text if text.strip() else f"No text could be extracted from {file_path}."
        except Exception as e:
            return f"Error reading PDF with PyMuPDF: {e}"

# --- Classe principale de l'assistant ---
class OracleAnalysisAssistant:
    def __init__(self):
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
        print(f"🚀 Lancement de la mission avec 3 agents sur le fichier : {pdf_path}")

        # 1. Initialisation des outils
        pdf_reader_tool = LocalPDFReaderTool()
        web_search_tool = SerperDevTool()
        website_scraper_tool = ScrapeWebsiteTool()

        if not os.getenv('SERPER_API_KEY'):
            print("⚠️  Attention: La variable d'environnement SERPER_API_KEY n'est pas configurée.")

        # 2. Création des agents
        analyst_cfg = self.agents_config['cahier_charge_analyst']
        analyst_agent = Agent(role=analyst_cfg['role'], goal=analyst_cfg['goal'], backstory=analyst_cfg['backstory'], verbose=True, tools=[pdf_reader_tool], llm=self.ollama_llm)

        researcher_cfg = self.agents_config['oracle_syntax_researcher']
        researcher_agent = Agent(role=researcher_cfg['role'], goal=researcher_cfg['goal'], backstory=researcher_cfg['backstory'], verbose=True, tools=[web_search_tool, website_scraper_tool], llm=self.ollama_llm)

        implementer_cfg = self.agents_config['oracle_script_implementer']
        implementer_agent = Agent(role=implementer_cfg['role'], goal=implementer_cfg['goal'], backstory=implementer_cfg['backstory'], verbose=True, llm=self.ollama_llm)

        # 3. Création des tâches
        analyze_cfg = self.tasks_config['analyze_cahier_charge']
        analysis_task = Task(
            # MODIFICATION 1: Utiliser un placeholder {file_path}
            description=f"Utilise l'outil 'Local PDF Reader' pour lire le document situé à '{pdf_path}'. Ensuite, suis les instructions pour produire le rapport attendu.",
            expected_output=analyze_cfg['expected_output'],
            agent=analyst_agent
        )

        research_cfg = self.tasks_config['research_oracle_syntax']
        research_task = Task(description=research_cfg['description'], expected_output=research_cfg['expected_output'], agent=researcher_agent, context=[analysis_task])

        guide_cfg = self.tasks_config['generate_implementation_guide']
        guide_task = Task(description=guide_cfg['description'], expected_output=guide_cfg['expected_output'], agent=implementer_agent, context=[analysis_task, research_task])

        # 4. Configuration de la Crew
        self.crew = Crew(
            agents=[analyst_agent, researcher_agent, implementer_agent],
            tasks=[analysis_task, research_task, guide_task],
            process=Process.sequential,
            verbose=True
        )

        # 5. Démarrage de la mission
        # MODIFICATION 2: Passer le chemin du fichier via le dictionnaire 'inputs'
        result = self.crew.kickoff(inputs={'file_path': pdf_path})

        self.save_results(result, pdf_path)
        return result

    def save_results(self, result, pdf_path):
        output_dir = Path("output")
        output_dir.mkdir(exist_ok=True)
        pdf_name = Path(pdf_path).stem
        output_file = output_dir / f"guide_implementation_{pdf_name}.md"
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(f"# Guide d'Implémentation Oracle pour : {pdf_path}\n\n---\n\n{result}")
            print(f"📄 Guide final sauvegardé dans : {output_file}")
        except Exception as e:
            print(f"⚠️ Impossible de sauvegarder les résultats : {e}")

def main():
    print("🔹 Assistant d'Implémentation Oracle avec CrewAI 🔹")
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