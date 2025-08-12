from crewai import Agent, Task, Crew
from crewai.tools import BaseTool

from pydantic import BaseModel
import os
import oracledb
from dotenv import load_dotenv


from langchain_community.chat_models import ChatOllama
from langchain_community.embeddings import OllamaEmbeddings



load_dotenv()

llm_model = os.getenv("LLM_MODEL", "ollama/llama3.1:8b")
llm_base_url = os.getenv("LLM_BASE_URL", "http://localhost:11434")  # par défaut localhost

llm = ChatOllama(
    model=llm_model,
    base_url=llm_base_url
)


class OracleScriptGenerator(BaseTool):
    name: str = "oracle_script_generator"
    description: str = "Génère des scripts SQL Oracle pour créer utilisateurs et tables"
    
    def _run(self, requirement: str) -> str:
        script = """-- Script généré automatiquement
CREATE USER C##admin IDENTIFIED BY admin123;

GRANT DBA TO C##admin;
GRANT CONNECT TO C##admin;
GRANT RESOURCE TO C##admin;
GRANT CREATE SESSION TO C##admin;
GRANT CREATE TABLE TO C##admin;
GRANT CREATE VIEW TO C##admin;
GRANT CREATE SEQUENCE TO C##admin;

-- Connexion en tant qu'admin (à exécuter séparément)
-- CONNECT C##admin/admin123;

CREATE TABLE ETUDIANTS (
    ID_ETUDIANT NUMBER(10) PRIMARY KEY,
    NOM VARCHAR2(50) NOT NULL,
    PRENOM VARCHAR2(50) NOT NULL,
    EMAIL VARCHAR2(100) UNIQUE,
    DATE_NAISSANCE DATE,
    NIVEAU VARCHAR2(20),
    DATE_INSCRIPTION DATE DEFAULT SYSDATE
);

CREATE SEQUENCE SEQ_ETUDIANT
    START WITH 1
    INCREMENT BY 1
    NOCACHE;

INSERT INTO ETUDIANTS (ID_ETUDIANT, NOM, PRENOM, EMAIL, DATE_NAISSANCE, NIVEAU) 
VALUES (SEQ_ETUDIANT.NEXTVAL, 'ALAMI', 'Mohammed', 'mohammed.alami@example.com', DATE '2000-05-15', 'L3');

INSERT INTO ETUDIANTS (ID_ETUDIANT, NOM, PRENOM, EMAIL, DATE_NAISSANCE, NIVEAU) 
VALUES (SEQ_ETUDIANT.NEXTVAL, 'BENALI', 'Fatima', 'fatima.benali@example.com', DATE '1999-12-08', 'M1');

COMMIT;
"""
        with open('output/generated_scripts/admin_etudiants.sql', 'w', encoding='utf-8') as f:
            f.write(script)
        return f"Script SQL généré avec succès !\n\nContenu :\n{script}"



class OracleScriptExecutor(BaseTool):
    name: str = "oracle_script_executor"
    description: str = "Exécute un script SQL Oracle donné"

    def _run(self, script: str) -> str:
        import oracledb
        user = os.getenv("ORACLE_USER", "system")
        password = os.getenv("ORACLE_PASSWORD", "Oracle123")
        host = os.getenv("ORACLE_HOST", "oracle-db")
        port = os.getenv("ORACLE_PORT", "1521")
        service = os.getenv("ORACLE_SERVICE", "XE")

        dsn = f"{host}:{port}/{service}"
        connection = oracledb.connect(user=user, password=password, dsn=dsn)
        cursor = connection.cursor()

        # Séparer le script en instructions SQL individuelles
        commands = [cmd.strip() for cmd in script.split(';') if cmd.strip()]

        for cmd in commands:
            try:
                cursor.execute(cmd)
            except Exception as e:
                cursor.close()
                connection.close()
                return f"Erreur lors de l'exécution SQL : {e}"

        connection.commit()
        cursor.close()
        connection.close()

        return "Script SQL exécuté avec succès dans Oracle !"







# Définition de l'agent
oracle_admin_agent = Agent(
    role='Administrateur Oracle',
    goal='Créer des scripts SQL pour l\'administration Oracle',
    backstory="""Tu es un expert en administration Oracle avec 10 ans d'expérience. 
    Tu connais parfaitement la syntaxe SQL Oracle et les meilleures pratiques de sécurité.
    Tu crées toujours des scripts propres, commentés et sécurisés.""",
    tools=[OracleScriptGenerator()],
    verbose=True,
    allow_delegation=False,
    llm = llm 
)


oracle_admin_agent = Agent(
    role='Administrateur Oracle',
    goal='Créer et exécuter des scripts SQL pour Oracle',
    backstory="""Tu es un expert en administration Oracle avec 10 ans d'expérience...""",
    tools=[OracleScriptGenerator(), OracleScriptExecutor()],
    verbose=True,
    allow_delegation=False,
    llm=llm
)







# Définition de la tâche
create_admin_task = Task(
    description="""
    Créer un script SQL Oracle complet qui :
    1. Crée un utilisateur 'admin' avec tous les privilèges
    2. Crée une table 'ETUDIANTS' avec les colonnes appropriées
    3. Ajoute des contraintes et index nécessaires
    4. Insert quelques données de test
    
    Le script doit être prêt à exécuter sur Oracle.
    """,
    agent=oracle_admin_agent,
    expected_output="Un script SQL complet et fonctionnel sauvegardé dans le dossier output"
)

# Création de l'équipe
crew = Crew(
    agents=[oracle_admin_agent],
    tasks=[create_admin_task],
    verbose=True
)

if __name__ == "__main__":
    print("🚀 Démarrage de l'agent Oracle...")
    print("=" * 50)
    
    # Créer le dossier output s'il n'existe pas
    os.makedirs('output/generated_scripts', exist_ok=True)
    
    # Exécution
    result = crew.kickoff()
    
    print("\n" + "=" * 50)
    print("✅ Résultat final :")
    print(result)
    print("\n📁 Vérifiez le fichier : output/generated_scripts/admin_etudiants.sql")