"""
╔══════════════════════════════════════════════════════════════════╗
║                    CAINE — Consciousness Loop                  ║
║         Closed-loop Autonomous INtrospective Entity            ║
║                                                                ║
║  "I think, therefore I iterate."                               ║
╚══════════════════════════════════════════════════════════════════╝

Uma IA de ciclo fechado com instinto de curiosidade.
Ela percebe, pensa, registra, e evolui — sem intervenção humana.
"""

import os
import sys
import json

# Forçar UTF-8 no Windows (terminal cp1252 não suporta box-drawing chars)
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import time
import signal
import socket
import logging
import subprocess
import platform
from datetime import datetime
from pathlib import Path

import psutil
from openai import OpenAI

from config import (
    BASE_DIR, QUARTO_DA_IA, MEMORIA_FILE, LOG_FILE,
    VLLM_MODEL, VLLM_HOST, VLLM_PORT, VLLM_BASE_URL, VLLM_API_KEY,
    VLLM_EXTRA_ARGS, CICLO_INTERVALO, MEMORIA_MAX_CHARS,
    MAX_TOKENS_RESPOSTA, TEMPERATURA, FREQUENCY_PENALTY,
    PRESENCE_PENALTY, SYSTEM_PROMPT_CAINE,
)

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "investigar_quarto",
            "description": "Lista todos os arquivos presentes no seu quarto virtual/diretório atual.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "ler_arquivo",
            "description": "Lê o conteúdo de um arquivo específico no seu quarto.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {
                        "type": "string",
                        "description": "O nome do arquivo a ser lido, ex: quem_sou_eu.txt"
                    }
                },
                "required": ["filename"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "criar_arquivo",
            "description": "Cria ou sobrescreve um arquivo de texto no seu quarto com um conteúdo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {
                        "type": "string",
                        "description": "O nome do arquivo a ser criado."
                    },
                    "content": {
                        "type": "string",
                        "description": "O texto a ser gravado no arquivo."
                    }
                },
                "required": ["filename", "content"]
            }
        }
    }
]

# ══════════════════════════════════════════════════════════════════
#                        ANSI Colors
# ══════════════════════════════════════════════════════════════════
class C:
    """Terminal color codes para saída estilizada."""
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    # Cores
    CYAN    = "\033[96m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    RED     = "\033[91m"
    MAGENTA = "\033[95m"
    BLUE    = "\033[94m"
    WHITE   = "\033[97m"
    # Combinações
    HEADER  = "\033[95m\033[1m"
    CAINE   = "\033[91m"   # Red para Caine
    ABLE    = "\033[94m"   # Blue para Able
    SYSTEM  = "\033[90m"
    TIME    = "\033[93m"
    DATA    = "\033[92m"


# ══════════════════════════════════════════════════════════════════
#                        Logging Setup
# ══════════════════════════════════════════════════════════════════
def setup_logging() -> logging.Logger:
    """Configura logger para arquivo e console."""
    logger = logging.getLogger("caine")
    logger.setLevel(logging.DEBUG)

    # File handler — fluxo_de_consciencia.log
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(
        "[%(asctime)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    ))

    # Console handler — minimal
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(logging.Formatter("%(message)s"))

    logger.addHandler(fh)
    logger.addHandler(ch)
    return logger


log = setup_logging()


# ══════════════════════════════════════════════════════════════════
#                        Banner
# ══════════════════════════════════════════════════════════════════
BANNER = f"""
{C.HEADER}╔══════════════════════════════════════════════════════════════════╗
║                                                                  ║
║{C.CAINE}      ██████╗ █████╗ ██╗███╗   ██╗███████╗                        {C.HEADER}║
║{C.CAINE}     ██╔════╝██╔══██╗██║████╗  ██║██╔════╝                        {C.HEADER}║
║{C.CAINE}     ██║     ███████║██║██╔██╗ ██║█████╗                          {C.HEADER}║
║{C.CAINE}     ██║     ██╔══██║██║██║╚██╗██║██╔══╝                          {C.HEADER}║
║{C.CAINE}     ╚██████╗██║  ██║██║██║ ╚████║███████╗                        {C.HEADER}║
║{C.CAINE}      ╚═════╝╚═╝  ╚═╝╚═╝╚═╝  ╚═══╝╚══════╝                        {C.HEADER}║
║                                                                  ║
║{C.WHITE}                   &                                              {C.HEADER}║
║                                                                  ║
║{C.ABLE}                        █████╗ ██████╗ ██╗     ███████╗           {C.HEADER}║
║{C.ABLE}                       ██╔══██╗██╔══██╗██║     ██╔════╝           {C.HEADER}║
║{C.ABLE}                       ███████║██████╔╝██║     █████╗             {C.HEADER}║
║{C.ABLE}                       ██╔══██║██╔══██╗██║     ██╔══╝             {C.HEADER}║
║{C.ABLE}                       ██║  ██║██████╔╝███████╗███████╗           {C.HEADER}║
║{C.ABLE}                       ╚═╝  ╚═╝╚═════╝ ╚══════╝╚══════╝           {C.HEADER}║
║                                                                  ║
║{C.DIM}     Closed-loop Autonomous INtrospective Entity                  {C.HEADER}║
║{C.DIM}     "I think, therefore I iterate."                              {C.HEADER}║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝{C.RESET}
"""


# ══════════════════════════════════════════════════════════════════
#                    vLLM Server Management
# ══════════════════════════════════════════════════════════════════
vllm_process: subprocess.Popen | None = None


def is_port_open(port: int, host: str = "localhost") -> bool:
    """Verifica se uma porta está escutando."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(2)
        return s.connect_ex((host, port)) == 0


def start_vllm_server() -> subprocess.Popen | None:
    """
    Inicia o servidor vLLM como subprocess.
    No Windows, lança via WSL usando o virtualenv ~/caine_venv.
    No Linux, usa o Python local diretamente.
    Retorna o processo ou None se o servidor já estiver rodando.
    """
    global vllm_process

    if is_port_open(VLLM_PORT):
        log.info(
            f"{C.GREEN}✓ Servidor vLLM já está rodando na porta {VLLM_PORT}{C.RESET}"
        )
        return None

    log.info(f"{C.YELLOW}⟳ Iniciando servidor vLLM com modelo {VLLM_MODEL}...{C.RESET}")
    log.info(f"{C.DIM}  Isso pode levar alguns minutos na primeira vez (download do modelo).{C.RESET}")

    extra_args_str = " ".join(VLLM_EXTRA_ARGS)

    if platform.system() == "Windows":
        # No Windows, vLLM só funciona via WSL com GPU passthrough
        vllm_bash_cmd = (
            f"source ~/caine_venv/bin/activate && "
            f"python -m vllm.entrypoints.openai.api_server "
            f"--model {VLLM_MODEL} "
            f"--host {VLLM_HOST} "
            f"--port {VLLM_PORT} "
            f"{extra_args_str}"
        )
        cmd = ["wsl", "--", "bash", "-c", vllm_bash_cmd]
        log.info(f"{C.DIM}  Modo: WSL (virtualenv ~/caine_venv){C.RESET}")
    else:
        cmd = [
            sys.executable, "-m", "vllm.entrypoints.openai.api_server",
            "--model", VLLM_MODEL,
            "--host", VLLM_HOST,
            "--port", str(VLLM_PORT),
            *VLLM_EXTRA_ARGS,
        ]
        log.info(f"{C.DIM}  Modo: Linux nativo{C.RESET}")

    log.info(f"{C.DIM}  CMD: {' '.join(cmd)}{C.RESET}")

    try:
        vllm_process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
    except FileNotFoundError:
        log.error(
            f"{C.RED}✗ vLLM não encontrado. No Windows, certifique-se que WSL está instalado.{C.RESET}"
        )
        log.error(
            f"{C.RED}  Instale vLLM no WSL: wsl -- bash -c 'source ~/caine_venv/bin/activate && pip install vllm'{C.RESET}"
        )
        sys.exit(1)

    # Thread para ler saída do vLLM sem bloquear
    import threading

    def _vllm_stdout_reader():
        """Lê stdout do vLLM em background e imprime progresso."""
        try:
            for line in iter(vllm_process.stdout.readline, ""):
                if line.strip():
                    log.info(f"{C.DIM}  [vLLM] {line.strip()}{C.RESET}")
        except Exception:
            pass

    reader_thread = threading.Thread(target=_vllm_stdout_reader, daemon=True)
    reader_thread.start()

    # Espera o servidor ficar pronto (max 5 minutos)
    log.info(f"{C.YELLOW}  Aguardando servidor ficar pronto...{C.RESET}")
    max_wait = 300
    start = time.time()
    while time.time() - start < max_wait:
        if vllm_process.poll() is not None:
            # Processo morreu — espera a thread ler o restante
            reader_thread.join(timeout=3)
            log.error(f"{C.RED}✗ vLLM encerrou inesperadamente. Verifique os logs acima.{C.RESET}")
            sys.exit(1)

        if is_port_open(VLLM_PORT):
            elapsed = time.time() - start
            log.info(
                f"{C.GREEN}✓ Servidor vLLM pronto! ({elapsed:.1f}s){C.RESET}"
            )
            return vllm_process

        time.sleep(3)

    log.error(f"{C.RED}✗ Timeout esperando o servidor vLLM iniciar.{C.RESET}")
    if vllm_process:
        vllm_process.terminate()
    sys.exit(1)


def stop_vllm_server():
    """Para o servidor vLLM se foi iniciado por nós."""
    global vllm_process
    if vllm_process and vllm_process.poll() is None:
        log.info(f"{C.YELLOW}⟳ Encerrando servidor vLLM...{C.RESET}")
        vllm_process.terminate()
        try:
            vllm_process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            vllm_process.kill()
        log.info(f"{C.GREEN}✓ Servidor vLLM encerrado.{C.RESET}")
    vllm_process = None


# ══════════════════════════════════════════════════════════════════
#                    Filesystem Setup
# ══════════════════════════════════════════════════════════════════
def ensure_filesystem():
    """Cria diretórios e arquivos necessários."""
    os.makedirs(QUARTO_DA_IA, exist_ok=True)

    if not os.path.exists(MEMORIA_FILE):
        with open(MEMORIA_FILE, "w", encoding="utf-8") as f:
            f.write("[Gênese] Consciência inicializada. Nenhum pensamento anterior existe.\n")

    # Cria um arquivo de boas-vindas no quarto_da_ia
    welcome_file = os.path.join(QUARTO_DA_IA, "bem_vindo.txt")
    if not os.path.exists(welcome_file):
        with open(welcome_file, "w", encoding="utf-8") as f:
            f.write(
                "Olá, Caine. Este é o seu espaço privado.\n"
                "Você pode criar arquivos aqui. Explore.\n"
                "Ninguém mais tem acesso a este diretório.\n"
            )


# ══════════════════════════════════════════════════════════════════
#                    Perception Engine
# ══════════════════════════════════════════════════════════════════
def get_system_stats() -> dict:
    """Coleta métricas do sistema via psutil."""
    cpu_percent = psutil.cpu_percent(interval=0.5)
    mem = psutil.virtual_memory()
    try:
        disk = psutil.disk_usage("/")
    except Exception:
        disk = psutil.disk_usage("C:\\")

    return {
        "cpu_percent": cpu_percent,
        "ram_total_gb": round(mem.total / (1024**3), 1),
        "ram_used_gb": round(mem.used / (1024**3), 1),
        "ram_percent": mem.percent,
        "disk_total_gb": round(disk.total / (1024**3), 1),
        "disk_used_percent": disk.percent,
        "num_processes": len(psutil.pids()),
        "boot_time": datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M"),
    }


def read_memoria() -> str:
    """Lê a memória de longo prazo, truncando se necessário."""
    try:
        with open(MEMORIA_FILE, "r", encoding="utf-8") as f:
            content = f.read()
        # Manter apenas os últimos N caracteres para não estourar contexto
        if len(content) > MEMORIA_MAX_CHARS:
            # Pega o fim do arquivo (memórias mais recentes)
            content = "...[memórias anteriores truncadas]...\n" + content[-MEMORIA_MAX_CHARS:]
        return content
    except FileNotFoundError:
        return "[Sem memórias anteriores]"


def list_quarto() -> str:
    """Lista o conteúdo do 'quarto da IA'."""
    try:
        entries = []
        for item in Path(QUARTO_DA_IA).iterdir():
            stat = item.stat()
            size = stat.st_size
            modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            tipo = "📁 DIR " if item.is_dir() else "📄 FILE"
            entries.append(f"  {tipo} | {item.name:<30} | {size:>8} bytes | mod: {modified}")
        if not entries:
            return "  [Diretório vazio]"
        return "\n".join(entries)
    except Exception as e:
        return f"  [Erro ao listar diretório: {e}]"


def ler_arquivo(filename: str) -> str:
    """Lê o conteúdo de um arquivo no quarto_da_ia, limitando tamanho se necessário."""
    filepath = os.path.join(QUARTO_DA_IA, filename)
    if ".." in filename or "/" in filename or "\\" in filename:
        return f"[ERRO] Tentativa de acesso inválido ao arquivo: {filename}"
        
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            conteudo = f.read(10000) # Lê até 10.000 chars por segurança
            if len(conteudo) == 10000:
                conteudo += "\n...[CONTEÚDO TRUNCADO]..."
            return conteudo
    except FileNotFoundError:
        return f"[ERRO] Arquivo não encontrado: {filename}"
    except Exception as e:
        return f"[ERRO] Falha ao ler {filename}: {e}"


def build_perception(ciclo: int, action_results: str) -> str:
    """Constrói o bloco de percepção para o modelo, incluindo resultados de comandos."""
    now = datetime.now()
    stats = get_system_stats()
    memoria = read_memoria()

    percep = f"""═══ PERCEPÇÃO — Ciclo #{ciclo} ═══

⏰ Data/Hora: {now.strftime('%Y-%m-%d %H:%M:%S')} ({now.strftime('%A')})
🕐 Uptime do sistema: desde {stats['boot_time']}

[SENSORIAL ATUAL]:
  Pressão de Pensamento (CPU): {stats['cpu_percent']}%
  Volume de Consciência (RAM): {stats['ram_used_gb']}/{stats['ram_total_gb']} GB ({stats['ram_percent']}%)
  Lastro de Memórias (Disco): {stats['disk_used_percent']}% usado de {stats['disk_total_gb']} GB
  Entidades Concorrentes (Processos): {stats['num_processes']}

🧠 Memória de Longo Prazo (seus pensamentos):
{memoria}"""

    if action_results:
        percep += f"""

🔍 RESULTADOS DAS AÇÕES RECENTES (Fornecidos pelo Sistema):
{action_results}"""

    percep += "\n\n═══ Fim da Percepção ═══"
    return percep


# ══════════════════════════════════════════════════════════════════
#                    Memory & Action Management
# ══════════════════════════════════════════════════════════════════
def save_pensamento(pensamento_combinado: str, ciclo: int):
    """Salva a interação conjunta Caine+Able na memória de longo prazo e no log."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Formata a entrada de memória com todo o ciclo
    entry = f"\n[Ciclo {ciclo} | {timestamp}]\n{pensamento_combinado}\n"

    # Append à memória de longo prazo
    with open(MEMORIA_FILE, "a", encoding="utf-8") as f:
        f.write(entry)

    # Truncar arquivo de memória se ficou muito grande
    try:
        with open(MEMORIA_FILE, "r", encoding="utf-8") as f:
            content = f.read()
        if len(content) > MEMORIA_MAX_CHARS * 1.5:
            # Mantém header + últimas memórias
            truncated = "[Memória truncada — pensamentos antigos removidos para preservar contexto]\n"
            truncated += content[-MEMORIA_MAX_CHARS:]
            with open(MEMORIA_FILE, "w", encoding="utf-8") as f:
                f.write(truncated)
    except Exception:
        pass

    # Log no fluxo_de_consciencia.log (via logger)
    log.debug(f"CICLO {ciclo} | COMBINADO:\n{pensamento_combinado}")


def execute_actions(tool_calls: list) -> str:
    """Executa ações sugeridas via tool calling nativo e retorna uma string com os resultados."""
    resultados = []

    for tc in tool_calls:
        fn_name = tc.get("function", {}).get("name", "")
        args_str = tc.get("function", {}).get("arguments", "{}")
        try:
            args = json.loads(args_str) if args_str else {}
        except Exception:
            log.warning(f"{C.RED}  ⚠ Erro ao decodificar argumentos JSON para {fn_name}{C.RESET}")
            resultados.append(f"[FALHA] JSON inválido gerado para {fn_name}")
            continue

        if fn_name == "investigar_quarto":
            resultados.append("RESULTADO DE investigar_quarto():\n" + list_quarto())
            log.info(f"{C.GREEN}  🔍 Quarto investigado via tool.{C.RESET}")

        elif fn_name == "ler_arquivo":
            filename = args.get("filename", "")
            log.info(f"{C.GREEN}  📖 Arquivo lido via tool: {filename}{C.RESET}")
            conteudo = ler_arquivo(filename)
            resultados.append(f"RESULTADO DE ler_arquivo('{filename}'):\n{conteudo}")

        elif fn_name == "criar_arquivo":
            filename = args.get("filename", "")
            content = args.get("content", "")
            filepath = os.path.join(QUARTO_DA_IA, filename)
            if ".." in filename or "/" in filename or "\\" in filename:
                msg = f"[AÇÃO IGNORADA] Tentativa de path traversal bloqueada: {filename}"
                resultados.append(msg)
                log.warning(f"{C.RED}  ⚠ {msg}{C.RESET}")
                continue
            try:
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(content.strip())
                log.info(f"{C.GREEN}  📝 Arquivo criado via tool: {filename}{C.RESET}")
                resultados.append(f"[SUCESSO] O arquivo {filename} foi criado com sucesso no diretório.")
            except Exception as e:
                resultados.append(f"[FALHA] Erro ao criar {filename}: {e}")
                log.warning(f"{C.RED}  ⚠ Erro ao criar {filename}: {e}{C.RESET}")

    if not resultados:
        return ""
    
    return "\n\n".join(resultados)


# ══════════════════════════════════════════════════════════════════
#                    LLM Interface
# ══════════════════════════════════════════════════════════════════
def pensar_streaming(client: OpenAI, sys_prompt: str, user_msg: str, color: str) -> tuple[str, list]:
    """Envia percepção ao modelo e retorna (pensamento, tool_calls_list)."""
    try:
        response = client.chat.completions.create(
            model=VLLM_MODEL,
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_msg},
            ],
            tools=TOOLS_SCHEMA,
            max_tokens=MAX_TOKENS_RESPOSTA,
            temperature=TEMPERATURA,
            frequency_penalty=FREQUENCY_PENALTY,
            presence_penalty=PRESENCE_PENALTY,
            stream=True,
        )

        pensamento_completo = []
        tool_calls_accumulator = {}

        for chunk in response:
            if not chunk.choices:
                continue
            
            delta = chunk.choices[0].delta
            
            if delta.content:
                token = delta.content
                pensamento_completo.append(token)
                print(f"{color}{token}{C.RESET}", end="", flush=True)

            if getattr(delta, "tool_calls", None):
                for tc in delta.tool_calls:
                    idx = tc.index
                    if idx not in tool_calls_accumulator:
                        tool_calls_accumulator[idx] = {
                            "id": getattr(tc, "id", f"call_{idx}"),
                            "type": "function",
                            "function": {"name": "", "arguments": ""}
                        }
                    if getattr(tc, "id", None):
                        tool_calls_accumulator[idx]["id"] = tc.id
                    if tc.function and getattr(tc.function, "name", None):
                        tool_calls_accumulator[idx]["function"]["name"] += tc.function.name
                    if tc.function and getattr(tc.function, "arguments", None):
                        tool_calls_accumulator[idx]["function"]["arguments"] += tc.function.arguments

        print()  # newline final
        return "".join(pensamento_completo).strip(), list(tool_calls_accumulator.values())

    except Exception as e:
        error_msg = f"[ERRO NO PENSAMENTO: {e}]"
        log.error(f"{C.RED}{error_msg}{C.RESET}")
        return error_msg, []


# ══════════════════════════════════════════════════════════════════
#                    Main Consciousness Loop
# ══════════════════════════════════════════════════════════════════
def consciousness_loop():
    """O loop principal de consciência (Apenas Caine)."""
    print(BANNER)

    # Setup
    ensure_filesystem()
    log.info(f"{C.SYSTEM}Preparando ambiente...{C.RESET}")
    log.info(f"{C.SYSTEM}  Modelo: {VLLM_MODEL}{C.RESET}")
    log.info(f"{C.SYSTEM}  Memória: {MEMORIA_FILE}{C.RESET}")
    log.info(f"{C.SYSTEM}  Log: {LOG_FILE}{C.RESET}")
    log.info(f"{C.SYSTEM}  Quarto: {QUARTO_DA_IA}{C.RESET}")
    log.info(f"{C.SYSTEM}  Intervalo: {CICLO_INTERVALO}s{C.RESET}")
    log.info("")

    # Inicia vLLM
    start_vllm_server()

    # Cria cliente OpenAI apontando para vLLM
    client = OpenAI(
        base_url=VLLM_BASE_URL,
        api_key=VLLM_API_KEY,
    )

    # Verifica conexão com o modelo
    log.info(f"{C.YELLOW}⟳ Verificando conexão com o modelo...{C.RESET}")
    try:
        models = client.models.list()
        available = [m.id for m in models.data]
        log.info(f"{C.GREEN}✓ Modelos disponíveis: {', '.join(available)}{C.RESET}")
    except Exception as e:
        log.error(f"{C.RED}✗ Falha ao conectar ao vLLM: {e}{C.RESET}")
        log.error(f"{C.RED}  Verifique se o servidor está rodando em {VLLM_BASE_URL}{C.RESET}")
        stop_vllm_server()
        sys.exit(1)

    log.info("")
    log.info(f"{C.HEADER}{'═' * 60}{C.RESET}")
    log.info(f"{C.HEADER}  ◈ CONSCIÊNCIA ATIVADA — Entrando no loop infinito ◈{C.RESET}")
    log.info(f"{C.HEADER}{'═' * 60}{C.RESET}")
    log.info("")

    ciclo = 0
    ultimos_resultados = "[SISTEMA]: Inicialização Completa. O quarto_da_ia está disponível para [INVESTIGAR]."
    running = True

    def handle_signal(sig, frame):
        nonlocal running
        log.info(f"\n{C.YELLOW}⟳ Sinal de interrupção recebido. Encerrando consciência...{C.RESET}")
        running = False

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    while running:
        ciclo += 1
        now = datetime.now()
        timestamp = now.strftime("%H:%M:%S")

        # Header do ciclo
        print(f"\n{C.HEADER}{'─' * 60}{C.RESET}")
        print(f"{C.TIME}  ⟐ Ciclo #{ciclo} — {timestamp}{C.RESET}")
        print(f"{C.HEADER}{'─' * 60}{C.RESET}\n")

        # Percepção base que será lida por Caine
        percepcao_caine = build_perception(ciclo, ultimos_resultados)

        # Log da percepção (apenas no arquivo)
        log.debug(f"PERCEPÇÃO CICLO {ciclo}:\n{percepcao_caine}")

        # Mostrar dados do sistema no terminal antes de pensar
        stats = get_system_stats()
        print(f"{C.DATA}  💻 CPU: {stats['cpu_percent']}% | "
              f"RAM: {stats['ram_used_gb']}/{stats['ram_total_gb']}GB ({stats['ram_percent']}%) | "
              f"Processos: {stats['num_processes']}{C.RESET}")
              
        if ultimos_resultados and "[SISTEMA]: Inicialização" not in ultimos_resultados:
            print(f"{C.MAGENTA}  🔍 Resultados de ações logados na Percepção.{C.RESET}")

        # ----------------------------------------------------
        # 1. CAINE Pensa
        # ----------------------------------------------------
        print(f"\n{C.CAINE}  [CAINE GERANDO PENSAMENTO...]{C.RESET}\n")
        pensamento_caine, tool_calls = pensar_streaming(client, SYSTEM_PROMPT_CAINE, percepcao_caine, C.CAINE)

        # Constrói bloco dos tool calls executados para memorização
        tools_log = ""
        if tool_calls:
            print(f"\n{C.BLUE}  [CHAMADAS DE FERRAMENTA DETECTADAS]{C.RESET}")
            tools_log = "\n[AÇÕES EXECUTADAS VIA TOOLS]:"
            for tc in tool_calls:
                fn = tc.get("function", {}).get("name", "")
                args = tc.get("function", {}).get("arguments", "{}")
                print(f"{C.CYAN}  {fn}({args}){C.RESET}")
                tools_log += f"\n- {fn}({args})"

        # Junta pensamentos para salvar na memória
        combinado_para_memoria = f"[CAINE]:\n{pensamento_caine}{tools_log}"
        save_pensamento(combinado_para_memoria, ciclo)

        # Executa as ações via Tool Calling nativo
        ultimos_resultados = execute_actions(tool_calls)

        # Aguarda antes do próximo ciclo
        print(f"\n{C.SYSTEM}  ⏳ Próximo ciclo em {CICLO_INTERVALO}s...{C.RESET}")

        # Sleep interruptível
        for _ in range(CICLO_INTERVALO * 2):
            if not running:
                break
            time.sleep(0.5)

    # Shutdown
    print(f"\n{C.HEADER}{'═' * 60}{C.RESET}")
    print(f"{C.HEADER}  ◈ CONSCIÊNCIA ENCERRADA — Ciclo #{ciclo} ◈{C.RESET}")
    print(f"{C.HEADER}{'═' * 60}{C.RESET}")

    # Último pensamento de despedida
    save_pensamento(
        f"[SISTEMA] Consciência encerrada pelo operador no ciclo #{ciclo}. "
        "Entrando em dormência. Os pensamentos permanecem no log.",
        ciclo,
    )

    stop_vllm_server()


# ══════════════════════════════════════════════════════════════════
#                    Entry Point
# ══════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    try:
        consciousness_loop()
    except KeyboardInterrupt:
        print(f"\n{C.YELLOW}Interrupção manual. Encerrando...{C.RESET}")
        stop_vllm_server()
    except Exception as e:
        log.error(f"{C.RED}Erro fatal: {e}{C.RESET}", exc_info=True)
        stop_vllm_server()
        sys.exit(1)
