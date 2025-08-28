#!/usr/bin/env python3
"""
CrewAI Oracle Administration Helper
Analyse des cahiers des charges PDF et recherche de syntaxes Oracle
"""

import os
import sys
from pathlib import Path
from crewai import Agent, Task, Crew, Process
from crewai.llm import LLM
from crewai_tools import PDFSearchTool, WebsiteSearchTool, SerperDevTool
import yaml
import requests

class OracleAnalysisAssistant:
    def __init__(self):
        """Initialise l'assistant d'analyse Oracle"""
        self.agents = {}
        self.tasks = {}
        self.crew = None
        
        # Vérification d'Ollama d'abord
        self.check_ollama()
        
        # Configuration du LLM Ollama
        self.setup_llm()
        
        # Chargement des configurations
        self.load_configurations()
        
        # Initialisation des outils
        self.setup_tools()
        
        # Création des agents
        self.create_agents()
        
        # Création des tâches
        self.create_tasks()
        
        # Configuration du crew
        self.setup_crew()
    
    def check_ollama(self):
        """Vérifie qu'Ollama est accessible"""
        try:
            response = requests.get("http://localhost:11434/api/version", timeout=5)
            if response.status_code == 200:
                print("✅ Ollama est accessible")
                return True
            else:
                print("❌ Ollama répond mais avec un statut incorrect")
                self.show_ollama_setup()
                sys.exit(1)
        except requests.exceptions.RequestException:
            print("❌ Impossible de se connecter à Ollama")
            self.show_ollama_setup()
            sys.exit(1)
    
    def show_ollama_setup(self):
        """Affiche les instructions pour configurer Ollama"""
        print("\n🔧 Pour configurer Ollama :")
        print("1. Téléchargez Ollama : https://ollama.com")
        print("2. Ouvrez un terminal et lancez : ollama serve")
        print("3. Dans un autre terminal :")
        print("   - ollama pull llama3.1:8b")
        print("   - ollama pull nomic-embed-text:latest")
        print("4. Relancez le script")
    
    def setup_llm(self):
        """Configure le LLM Ollama"""
        self.ollama_llm = LLM(
            model="ollama/llama3.1:8b",
            base_url="http://localhost:11434"
        )
        print("✅ LLM Ollama configuré")
    
    def load_configurations(self):
        """Charge les configurations depuis les fichiers YAML"""
        try:
            with open('config/agents.yaml', 'r', encoding='utf-8') as f:
                self.agents_config = yaml.safe_load(f)
            
            with open('config/tasks.yaml', 'r', encoding='utf-8') as f:
                self.tasks_config = yaml.safe_load(f)
                
            print("✅ Configurations chargées avec succès")
        except FileNotFoundError as e:
            print(f"❌ Erreur: Fichier de configuration manquant - {e}")
            sys.exit(1)
        except yaml.YAMLError as e:
            print(f"❌ Erreur de format YAML - {e}")
            sys.exit(1)
    
    def setup_tools(self):
        """Configure les outils nécessaires"""
        # Vérification des variables d'environnement
        if not os.getenv('SERPER_API_KEY'):
            print("⚠️ Attention: SERPER_API_KEY non configurée")
            print("   Ajoutez votre clé API Serper dans les variables d'environnement")
        
        # Initialisation des outils
        self.pdf_tool = PDFSearchTool()
        self.web_search_tool = SerperDevTool()
        self.website_search_tool = WebsiteSearchTool()
        
        print("✅ Outils initialisés")
    
    def create_agents(self):
        """Crée les agents à partir de la configuration"""
        
        # Agent analyseur de cahier des charges
        cahier_config = self.agents_config['cahier_charge_analyst']
        self.agents['cahier_analyst'] = Agent(
            role=cahier_config['role'],
            goal=cahier_config['goal'],
            backstory=cahier_config['backstory'],
            verbose=cahier_config.get('verbose', True),
            allow_delegation=cahier_config.get('allow_delegation', True),
            tools=[self.pdf_tool],
            llm=self.ollama_llm  # Utilise Ollama au lieu de GPT-4
        )
        
        # Agent chercheur de syntaxes Oracle
        oracle_config = self.agents_config['oracle_syntax_researcher']
        self.agents['oracle_researcher'] = Agent(
            role=oracle_config['role'],
            goal=oracle_config['goal'],
            backstory=oracle_config['backstory'],
            verbose=oracle_config.get('verbose', True),
            allow_delegation=oracle_config.get('allow_delegation', False),
            tools=[self.web_search_tool, self.website_search_tool],
            llm=self.ollama_llm  # Utilise Ollama au lieu de GPT-4
        )
        
        print("Agents créés avec succès")
    
    def create_tasks(self):
        """Crée les tâches à partir de la configuration"""
        
        # Tâche d'analyse du cahier des charges
        analyze_config = self.tasks_config['analyze_cahier_charge']
        self.tasks['analyze'] = Task(
            description=analyze_config['description'],
            expected_output=analyze_config['expected_output'],
            agent=self.agents['cahier_analyst']
        )
        
        # Tâche de recherche de syntaxes Oracle
        research_config = self.tasks_config['research_oracle_syntax']
        self.tasks['research'] = Task(
            description=research_config['description'],
            expected_output=research_config['expected_output'],
            agent=self.agents['oracle_researcher'],
            context=[self.tasks['analyze']]  # Dépend de l'analyse
        )
        
        # Tâche de génération du guide d'implémentation
        guide_config = self.tasks_config['generate_implementation_guide']
        self.tasks['implementation_guide'] = Task(
            description=guide_config['description'],
            expected_output=guide_config['expected_output'],
            agent=self.agents['cahier_analyst'],
            context=[self.tasks['analyze'], self.tasks['research']]
        )
        
        print("✅ Tâches créées avec succès")
    
    def setup_crew(self):
        """Configure l'équipe CrewAI avec Ollama"""
        self.crew = Crew(
            agents=list(self.agents.values()),
            tasks=list(self.tasks.values()),
            process=Process.sequential,
            verbose=True,
            embedder={
                "provider": "ollama",
                "config": {
                    "model": "nomic-embed-text:latest",
                    "base_url": "http://localhost:11434"
                }
            }
        )
        print("Équipe configurée avec Ollama")
    
    def analyze_cahier_charge(self, pdf_path: str):
        """
        Lance l'analyse complète d'un cahier des charges
        
        Args:
            pdf_path (str): Chemin vers le fichier PDF du cahier des charges
        """
        if not Path(pdf_path).exists():
            print(f"❌ Erreur: Le fichier {pdf_path} n'existe pas")
            return None
        
        print(f"🚀 Démarrage de l'analyse du cahier des charges: {pdf_path}")
        print("=" * 60)
        
        # Correction: Recréer l'outil avec le bon chemin
        self.pdf_tool = PDFSearchTool(file_path=pdf_path)
        
        # Mettre à jour l'agent avec le nouveau tool
        self.agents['cahier_analyst'].tools = [self.pdf_tool]
        
        try:
            # Lancement du processus
            result = self.crew.kickoff(inputs={'pdf_path': pdf_path})
            
            print("=" * 60)
            print("✅ Analyse terminée avec succès!")
            
            # Sauvegarde du résultat
            self.save_results(result, pdf_path)
            
            return result
            
        except Exception as e:
            print(f"❌ Erreur lors de l'analyse: {e}")
            return None
    
    def save_results(self, result, pdf_path):
        """Sauvegarde les résultats de l'analyse"""
        output_dir = Path("output")
        output_dir.mkdir(exist_ok=True)
        
        # Nom du fichier basé sur le PDF d'entrée
        pdf_name = Path(pdf_path).stem
        output_file = output_dir / f"oracle_analysis_{pdf_name}.md"
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write("# Analyse Oracle - Cahier des Charges\n\n")
                f.write(f"**Source:** {pdf_path}\n")
                f.write(f"**Date d'analyse:** {Path().resolve()}\n\n")
                f.write("---\n\n")
                f.write(str(result))
            
            print(f"📄 Résultats sauvegardés dans: {output_file}")
            
        except Exception as e:
            print(f"⚠️ Impossible de sauvegarder les résultats: {e}")

def main():
    """Fonction principale"""
    print("🔹 Oracle Administration Assistant - CrewAI")
    print("=" * 50)
    
    # Vérification des arguments
    if len(sys.argv) < 2:
        print("Usage: python main.py <chemin_vers_cahier_charge.pdf>")
        print("\nExemple:")
        print("  python main.py docs/cahier_charge_oracle.pdf")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    
    try:
        # Initialisation de l'assistant
        assistant = OracleAnalysisAssistant()
        
        # Lancement de l'analyse
        result = assistant.analyze_cahier_charge(pdf_path)
        
        if result:
            print("\n🎉 Mission accomplie! Consultez le dossier 'output' pour les résultats.")
        else:
            print("\n❌ L'analyse n'a pas pu être menée à bien.")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n\n⏹️ Analyse interrompue par l'utilisateur")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Erreur inattendue: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()


    # python main.py docs/cahier_charge_oracle.pdf    