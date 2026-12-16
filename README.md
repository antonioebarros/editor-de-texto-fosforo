# Notas

Editor local de texto e Markdown para Linux. Usa Python 3, PyQt6, Hunspell 1.7 e, opcionalmente, KWindowSystem 6 para desfoque. O dicionário pt-BR VERO acompanha o projeto em `dicionario/`, com os avisos e licenças do pacote Debian hunspell-pt-br 1:25.2.3-1.

## Executar e instalar

No Debian 13, se precisar instalar dependências, use

```sh
sudo apt install python3-pyqt6 libhunspell-1.7-0 libkf6windowsystem6 qt6-wayland qt6-translations-l10n git
```

Execute `python3 notas.py` ou `python3 notas.py arquivo.md`. Para adicionar ao menu de aplicativos e a **Abrir com → Notas** no Dolphin para texto e Markdown, execute `./instalar.sh` sem sudo. O atalho aponta para a pasta atual. Se mover a pasta, execute novamente. Para remover o atalho, exclua `fosforo-notas.desktop` em `~/.local/share/applications/` ou no diretório de aplicativos de XDG_DATA_HOME.

## Escrever

- Ctrl+N cria uma nota, Ctrl+O abre, Ctrl+S salva e Ctrl+Shift+S salva como.
- Ctrl+B, Ctrl+I e Ctrl+K inserem marcas de negrito, itálico e código. Ctrl+R alterna entre fonte e prévia. A prévia não carrega imagens externas nem abre links.
- Ctrl+F busca, Enter avança, Esc volta à escrita. Use Ctrl+A, Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+Z e Ctrl+Y ou o menu de contexto.
- Clique com o botão direito sobre uma palavra sublinhada para sugestões. O menu ••• permite desativar o corretor.
- Aparência salva fonte, tamanho, cor, brilho e transparência localmente via QSettings. O compositor controla a intensidade do desfoque. Use 0% de transparência para forçar o fundo sólido.

Use arquivos de texto UTF-8. A gravação usa QSaveFile para substituição atômica. O editor não sincroniza notas e não oferece criptografia. A área de transferência segue as configurações do desktop.

## Atualizar pelo GitHub

Publique o projeto num repositório confiável com a branch estável `main`. Instale usando `git clone https://github.com/USUARIO/REPOSITORIO.git`, entre na pasta clonada e execute `./instalar.sh`. Guarde notas fora dessa pasta.

Em **••• → Atualizar programa**, o Notas consulta o remoto HTTPS `origin` e incorpora a ponta da `main` somente por avanço direto do Git. Reabra o app após o aviso. O botão acompanha commits na main, inclusive os que não receberam uma tag de lançamento. Publique desenvolvimento em outra branch. O aplicativo confia no remoto e não verifica assinaturas. Dependências do sistema são gerenciadas pela distribuição. Arquivos ZIP sem histórico Git não permitem atualizar.

## Testes sem interface gráfica

```sh
python3 test_notas.py
QT_SCALE_FACTOR=1.5 python3 test_notas.py
```

## Markdown dinâmico e imagens

O cabeçalho usa uma linha. Em janelas estreitas, procure as ações em **•••**. Fora da linha do cursor, o editor esconde os marcadores de títulos, negrito, itálico e código em linha. Para ver a sintaxe em todas as linhas, desmarque **••• → Markdown dinâmico**. Enter continua listas e citações. Um segundo Enter numa linha vazia encerra a sequência.

Cole uma captura com Ctrl+V, arraste um arquivo ou use **+ Imagem** (Ctrl+Shift+I). A grade permite escolher várias imagens. As miniaturas são geradas localmente, em memória.

Ao salvar, o Notas incorpora os anexos no próprio Markdown como URLs de dados em Base64. Basta mover ou compartilhar o arquivo da nota. O editor mostra uma referência curta no lugar dos dados ao posicionar o cursor sobre a imagem. Outros editores podem exibir os dados codificados ou bloquear esse formato. A codificação aumenta o tamanho dos dados em cerca de um terço.

Imagens novas são reduzidas proporcionalmente até 1920 px no lado maior. O Notas prefere PNG e usa JPEG com qualidade 86 para imagens opacas quando isso economiza pelo menos 20% e o PNG ultrapassa 80 kB. GIFs são importados como imagem estática. Guarde originais se precisar de resolução integral.

**Notas antigas** continuam lendo a pasta `imagens/`. Abra e salve com Ctrl+S para incorporar os anexos. Os arquivos antigos são preservados, pois outras notas ou versões podem depender deles.

## Modo foco

Pressione **F11** ou use **••• → Modo foco**. Arraste pela faixa invisível de 24 px acima do texto para mover a janela. F11 ou Esc restaura os controles. Com a busca aberta, o primeiro Esc fecha a busca.

## Marca-texto

Selecione uma palavra ou um trecho de uma linha e use **Ctrl+Shift+H**, o clique direito ou **••• → Marca-texto**. Sem seleção, o atalho usa a palavra sob o cursor. Repita sobre o mesmo trecho para retirar. O arquivo registra `==texto==`, extensão que pode aparecer literalmente em outros leitores Markdown.

## Salvamento e privacidade

- Por padrão, após editar, o Notas tenta gravar em cerca de 3 segundos. Se outra aplicação alterou o arquivo, ele preserva o original e cria um rascunho local. Use **Salvar como** para manter as duas versões.
- Notas sem nome e edições com **••• → Salvar automaticamente** desligado também recebem rascunhos locais. Salvar ou descartar normalmente remove o rascunho da sessão. Após uma interrupção, abra a cópia oferecida na inicialização ou use **••• → Recuperar rascunhos**. Escolha um destino para salvar a cópia. Pode haver perda das últimas edições antes da gravação.
- **Histórico desta nota** abre como cópia uma das 20 versões de texto anteriores à gravação. Versões anteriores à incorporação dependem da pasta original de imagens. **Limpar histórico desta nota** apaga as versões do caminho atual. Apagar ou mover o arquivo pelo gerenciador não apaga essas cópias.
- Rascunhos ZIP com anexos e histórico de texto ficam em `$XDG_DATA_HOME/fosforo-notas` (normalmente `~/.local/share/fosforo-notas`). São arquivos locais sem criptografia, com permissões 600. A pasta onde você salva a nota, backups, área de transferência e sincronização do sistema têm políticas próprias. Não use o histórico como único backup.
- **Verificar imagens** confere a leitura do PNG ou JPEG e compara os 128 bits iniciais do SHA-256 com o nome do anexo. Essa verificação também ocorre ao abrir a nota. Ela detecta alterações acidentais e não autentica a origem da imagem.
- O programa prioriza PyQt6 do sistema. Nesta instalação há também uma cópia local dos módulos Debian em `.qt6/`, ignorada pelo Git. Para novos clones instale as dependências indicadas acima. Os diálogos de arquivo usam Qt diretamente.
