# RemoteForge

Software de acesso remoto gratuito para ver e controlar outro computador, com cifra ponta a ponta e acesso não assistido desligado por defeito.

> **Versão 0.1, experimental.** A ligação cifrada foi testada; a interface, a captura de ecrã, o controlo remoto e o instalador ainda precisam de testes.

## Funcionalidades

- Ver o ecrã principal e controlar rato e teclado
- ID único por dispositivo e código de sessão
- Ligação a vários PCs em janelas separadas
- Aceitação manual por defeito; acesso não assistido opcional
- Cifra ponta a ponta (SPAKE2 + ChaCha20-Poly1305)
- Sessões com limite de 24 horas
- Servidor relay próprio

## Instalação (Windows)

1. Instala o [Python](https://www.python.org/downloads/).
2. Descarrega este repositório.
3. Corre `instalar.bat`. O executável fica em `dist\RemoteForge.exe`.

## Como usar

1. No servidor, instala o Python e corre `py server.py` (porta TCP 5800).
2. Nos dois PCs, escreve `IP_DO_SERVIDOR:5800`, guarda e reinicia a app.
3. No PC que controla, escreve o ID e o código de sessão do PC remoto.
4. No PC remoto, clica em **Aceitar**.

Para ligar PCs em redes diferentes, o servidor tem de ter um endereço acessível pela internet.

## Segurança

- O acesso não assistido exige uma password com pelo menos 12 caracteres.
- O ficheiro `.remoteforge.json` guarda uma chave equivalente à password. Não o partilhes.
- O projeto não teve auditoria de segurança.
- Usa apenas em computadores teus ou com autorização do dono.

## Por fazer

- [ ] Multi-monitor
- [ ] Transferência de ficheiros e chat
- [ ] Wake-on-LAN
- [ ] Ligação direta P2P e religação automática
- [ ] Serviço Windows (UAC e ecrã de login)
- [ ] Linux e macOS
