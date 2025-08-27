# main.py
from crewai import Agent, Task, Crew, Process
from crewai_tools import PDFSearchTool, WebsiteSearchTool, SerperDevTool

import os
import sys
from pathlib import Path
import yaml
from dotenv import load_dotenv

# Utiliser le package officiel langchain-ollama
from langchain_ollama import ChatOllama, OllamaEmbeddings

load_dotenv()

# --- Créer l'objet LLM (instance) une fois et le réutiliser ---
# Remplace "llama3.1:8b" par la version que tu as téléchargée si besoin
llm = ChatOllama(model="llama3.1:8b")

# Embeddings Ollama — ne PAS passer provider ici
local_embeddings = OllamaEmbeddings(model="nomic-embed-text:latest")

class OracleAnalysisAssistant:
    def __init__(self):
        self.agents = {}
        self.tasks = {}
        self.crew = None

        self.load_configurations()
        self.setup_tools()
        self.create_agents()
        self.create_tasks()
        self.setup_crew()

    def load_configurations(self):
        try:
            with open('config/agents.yaml', 'r', encoding='utf-8') as f:
                self.agents_config = yaml.safe_load(f)
            with open('config/tasks.yaml', 'r', encoding='utf-8') as f:
                self.tasks_config = yaml.safe_load(f)
            print("Configurations chargées avec succès")
        except Exception as e:
            print(f"Erreur lors du chargement des configs: {e}")
            sys.exit(1)

    def setup_tools(self):
        if not os.getenv('SERPER_API_KEY'):
            print("Attention: SERPER_API_KEY non configurée")
        self.pdf_tool = PDFSearchTool()
        self.web_search_tool = SerperDevTool()
        self.website_search_tool = WebsiteSearchTool()
        print("Outils initialisés")

    def create_agents(self):
        """Important : passer l'objet llm (instance ChatOllama), pas un dict"""
        cahier_config = self.agents_config['cahier_charge_analyst']
        self.agents['cahier_analyst'] = Agent(
            role=cahier_config['role'],
            goal=cahier_config['goal'],
            backstory=cahier_config['backstory'],
            verbose=cahier_config.get('verbose', True),
            allow_delegation=cahier_config.get('allow_delegation', True),
            tools=[self.pdf_tool],
            llm=llm  # <--- objet ChatOllama
        )

        oracle_config = self.agents_config['oracle_syntax_researcher']
        self.agents['oracle_researcher'] = Agent(
            role=oracle_config['role'],
            goal=oracle_config['goal'],
            backstory=oracle_config['backstory'],
            verbose=oracle_config.get('verbose', True),
            allow_delegation=oracle_config.get('allow_delegation', False),
            tools=[self.web_search_tool, self.website_search_tool],
            llm=llm  # <--- même objet ou autre instance compatible si tu veux
        )
        print("Agents créés avec succès")

    def create_tasks(self):
        analyze_config = self.tasks_config['analyze_cahier_charge']
        self.tasks['analyze'] = Task(
            description=analyze_config['description'],
            expected_output=analyze_config['expected_output'],
            agent=self.agents['cahier_analyst']
        )

        research_config = self.tasks_config['research_oracle_syntax']
        self.tasks['research'] = Task(
            description=research_config['description'],
            expected_output=research_config['expected_output'],
            agent=self.agents['oracle_researcher'],
            context=[self.tasks['analyze']]
        )

        guide_config = self.tasks_config['generate_implementation_guide']
        self.tasks['implementation_guide'] = Task(
            description=guide_config['description'],
            expected_output=guide_config['expected_output'],
            agent=self.agents['cahier_analyst'],
            context=[self.tasks['analyze'], self.tasks['research']]
        )

        print("Tâches créées avec succès")

    def setup_crew(self):
        """Crew embedder peut indiquer provider: 'ollama' (côté CrewAI)"""
        self.crew = Crew(
            agents=list(self.agents.values()),
            tasks=list(self.tasks.values()),
            process=Process.sequential,
            verbose=True,
            embedder={
                "provider": "ollama",
                "config": {"model": "nomic-embed-text:latest"}
            }
        )
        print("✅ Équipe configurée")

    def analyze_cahier_charge(self, pdf_path: str):
        if not Path(pdf_path).exists():
            print(f"Erreur: Le fichier {pdf_path} n'existe pas")
            return None
        print(f"Démarrage de l'analyse du cahier des charges: {pdf_path}")
        print("=" * 60)

        # Fournir le PDF au tool si nécessaire
        self.pdf_tool = PDFSearchTool(file_path=pdf_path)

        try:
            result = self.crew.kickoff(inputs={'pdf_path': pdf_path})
            print("=" * 60)
            print("Analyse terminée avec succès!")
            self.save_results(result, pdf_path)
            return result
        except Exception as e:
            print(f"Erreur lors de l'analyse: {e}")
            return None

    def save_results(self, result, pdf_path):
        output_dir = Path("output")
        output_dir.mkdir(exist_ok=True)
        pdf_name = Path(pdf_path).stem
        output_file = output_dir / f"oracle_analysis_{pdf_name}.md"
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write("# Analyse Oracle - Cahier des Charges\n\n")
                f.write(f"**Source:** {pdf_path}\n")
                f.write(f"**Date d'analyse:** {Path().resolve()}\n\n")
                f.write("---\n\n")
                f.write(str(result))
            print(f"Résultats sauvegardés dans: {output_file}")
        except Exception as e:
            print(f"Impossible de sauvegarder les résultats: {e}")

def main():
    print("🔹 Oracle Administration Assistant - CrewAI")
    print("=" * 50)
    if len(sys.argv) < 2:
        print("Usage: python main.py <chemin_vers_cahier_charge.pdf>")
        sys.exit(1)

    pdf_path = sys.argv[1]
    try:
        assistant = OracleAnalysisAssistant()
        result = assistant.analyze_cahier_charge(pdf_path)
        if result:
            print("\nMission accomplie! Consultez le dossier 'output' pour les résultats.")
        else:
            print("\\ L'analyse n'a pas pu être menée à bien.")
    except KeyboardInterrupt:
        print("\n\nAnalyse interrompue par l'utilisateur")
    except Exception as e:
        print(f"\\ Erreur inattendue: {e}")

if __name__ == "__main__":
    main()
