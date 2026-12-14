# Enviar para mim

Copie uma mensagem no iPhone, dê dois toques atrás do aparelho e cole no Windows com **Ctrl + V**. Para trazer um texto, print ou arquivo do PC, dê três toques no iPhone e cole no app de destino.

**[Baixar para Windows x64](https://github.com/carlosvictorodrigues/enviar-para-mim/releases/latest/download/Enviar-para-mim-Windows-x64.zip)** · [Instalação](#configuração-inicial) · [Atalhos pelo QR](#instalar-pelo-qr) · [Privacidade](#acesso-e-privacidade)

O envio passa pela sua rede privada do Tailscale. O histórico fica no computador por padrão. O Google Drive é opcional. O PC precisa estar ligado e o aplicativo deve estar rodando na bandeja.

A primeira versão foi testada com um desktop Windows e um iPhone. O suporte a dois PCs foi testado em simulação e ainda precisa de validação com um notebook físico.

## No dia a dia

- **Dois toques no iPhone** enviam o que você copiou para o PC e para o histórico. Use **Ctrl + V** em um editor, em um aplicativo de imagens ou numa pasta do Explorador.
- **Três toques no iPhone** buscam o que está copiado no PC desbloqueado naquele momento. Use **Ctrl + C** para texto ou arquivos e **Win + Shift + S** para um print. Cole no iPhone. Selecione uma pasta do app Arquivos para colar documentos. Vários arquivos locais copiados juntos no Windows chegam em um ZIP. Pastas precisam ser compactadas primeiro.
- **Ctrl + Alt + C** no PC copia a seleção de texto e também a salva no histórico. Para guardar uma imagem ou um arquivo que já está copiado, use **Enviar o que já copiei** no menu da bandeja.
- **Painel**. Cole uma ou mais imagens, remova as que quiser e pressione **Ctrl + Enter** ou **Enviar**. Imagem e texto aparecem como itens separados. Para ver uma imagem maior, toque na miniatura. A prévia automática cobre formatos comuns de até 8 MiB. Use **Baixar** para obter o arquivo original recebido pelo app.
- **Explorador do Windows**. Selecione arquivos, clique com o botão direito e escolha **Enviar para → Enviar para mim**. No Windows 11, talvez seja necessário abrir **Mostrar mais opções**.
- Fechar a aba mantém o receptor na bandeja. **Sair** no menu do ícone encerra o receptor. O computador de destino precisa estar ligado, conectado e com o usuário logado.

## Configuração inicial

Você precisa de um PC Windows x64, de um iPhone com o app Atalhos e de internet na instalação. O instalador prepara o Python automaticamente em uma pasta temporária.

### Conectar os aparelhos

1. Instale o [Tailscale no Windows](https://tailscale.com/download/windows) no local padrão e faça login.
2. Instale o [Tailscale no iPhone](https://tailscale.com/docs/install/ios) e entre com a mesma conta pessoal. Autorize o perfil de VPN. Confira se o computador aparece na lista do iPhone e mantenha os dois conectados.
3. Para manter a conexão em Wi-Fi e dados móveis, confira [VPN On Demand](https://tailscale.com/docs/features/client/ios-vpn-on-demand). Não é preciso usar nó de saída, abrir portas no roteador nem ativar o Funnel.

### Instalar no Windows

1. Baixe o [ZIP de instalação](https://github.com/carlosvictorodrigues/enviar-para-mim/releases/latest/download/Enviar-para-mim-Windows-x64.zip) e extraia a pasta inteira. Para atualizar, use uma pasta nova e escolha **Sair** no ícone da bandeja antes de instalar.
2. Execute **Instalar.cmd**. Aguarde o preparo do aplicativo. O instalador baixa o [uv](https://docs.astral.sh/uv/), o Python e as dependências. Confere o SHA-256 do uv e os hashes dos pacotes em `requirements.txt`. O executável gerado localmente não tem assinatura digital. O instalador não pede credenciais do Google nem do Tailscale.
3. Quando aparecer a seleção de pasta, clique em **Cancelar** para manter o histórico local na primeira instalação. Para sincronizar, escolha uma pasta privada no [Drive para computador](https://support.google.com/drive/answer/10838124?hl=pt-BR). O aplicativo cria a subpasta **Enviar para mim**. Cancelar durante uma atualização preserva a escolha anterior.
4. Na tela **Configurar iPhone**, siga [Instalar pelo QR](#instalar-pelo-qr). Para reabrir a tela, use o menu do ícone na bandeja do Windows.

Para consultar o histórico no iPhone, use uma aba comum no Safari. Em **Compartilhar → Adicionar à Tela de Início**, deixe **Abrir como App da Web** desligado, se disponível, para manter o acesso salvo no Safari. Se perder o acesso, abra um novo QR. Os gestos funcionam sem abrir o Safari depois da configuração.

### Se o QR não aparecer

Confira a conta nos dois aparelhos, o [MagicDNS](https://tailscale.com/docs/features/magicdns) e a instalação em `%ProgramFiles%\Tailscale`. Com o aplicativo aberto, use `tailscale status` e [`tailscale serve status`](https://tailscale.com/docs/reference/tailscale-cli/serve) no PowerShell. O aplicativo usa a porta 41853 no Tailscale e encaminha para 127.0.0.1 na porta 41854. Verifique se já há outro serviço usando a porta 41853. Se o acesso ao Serve depender de uma aprovação na sua rede, consulte o administrador. Não publique a saída desses comandos, QR codes ou links privados.

## Atalhos e menu Compartilhar

### Instalar pelo QR

1. Com o PC desbloqueado, abra **Configurar iPhone** e leia o primeiro QR no Safari.
2. Toque em **Instalar EPM Enviar**. Abra o arquivo em Downloads e escolha **Adicionar Atalho**. Volte à mesma aba e repita com **EPM Receber**. Preserve os nomes. Para atualizar a partir das versões 1 e 2 ou trocar de modo, baixe os dois arquivos, substitua os dois atalhos EPM e refaça a ativação. Não renomeie o arquivo de configuração. Evite duplicatas com sufixo numérico. Preserve os atalhos manuais.
3. Toque em **Configurar meus computadores**. O Safari abre [EPM Receber com um endereço temporário](https://support.apple.com/pt-br/guide/shortcuts/apd624386f42/9.0/ios/26). Confira o nome do seu PC antes de confirmar. Autorize o acesso solicitado. O código vale uma vez, no iPhone que abriu o QR, por até 10 minutos. Se expirar, reabra a tela no PC e escaneie novamente.
4. Copie um texto no iPhone, execute **EPM Enviar** e cole no Windows. Copie outro texto no Windows, execute **EPM Receber** e cole no Notas. Teste também uma imagem e um documento.
5. Após validar, abra [Ajustes → Acessibilidade → Toque → Tocar Atrás](https://support.apple.com/pt-br/111772). Associe dois toques a **EPM Enviar** e três a **EPM Receber**. Os atalhos antigos continuam disponíveis.

O [Shortcuty](https://github.com/Shortcuty/Signing-Server-API-Documentation) assinou os dois modelos genéricos nas variantes padrão e com reserva. A padrão funciona sem o atalho EPM Online. O aplicativo entrega os arquivos pelo próprio PC e não consulta o serviço durante a instalação ou as transferências. O arquivo privado **EnviarParaMim-v3.txt** (ou **EnviarParaMim-v3-reserva.txt** no modo com reserva) na pasta do Atalhos contém os endereços dos dois gestos e pode sincronizar pelo iCloud Drive. Não compartilhe o arquivo. Para mudar o PC, repita a configuração pelo QR. O novo perfil substitui o anterior. Para invalidar os acessos, veja **Acesso e privacidade**.

### Atualizar só o EPM Enviar

Se a versão 3 já está configurada, escaneie o primeiro QR e faça apenas o passo 1 no Safari. Abra o download mais recente de **EPM Enviar** (versão 4) e escolha **Substituir**. Mantenha **EPM Receber** (versão 3) e o arquivo de configuração. Se usa a reserva do notebook, marque essa opção antes do download para manter o mesmo modo.

O botão de execução e os dois toques leem a área de transferência explicitamente. Pelo menu Compartilhar o atalho envia o item escolhido. Se nada estiver copiado, o envio direto para com um aviso.

### Configuração manual

Para manter os atalhos anteriores ou se a importação falhar, abra **Configuração manual** na mesma tela do Safari. Use **Copiar envio** e **Copiar recebimento** e cole cada endereço no atalho correspondente. Mantenha os links em segredo.

#### Enviar ao PC com dois toques ou pelo menu Compartilhar

Se os dois toques já funcionam, mantenha o endereço, o método e o gesto. Edite o atalho original em **Atalhos → …**.

1. Toque no botão **ⓘ** e ative **Mostrar ao Compartilhar**. No bloco **Receber**, mantenha qualquer tipo de entrada.
2. Na linha sobre falta de entrada, toque em **Continuar → Obter Área de Transferência**. Essa opção mantém os dois toques.
3. Confira as ações **URL** com o endereço de envio `/s/` e **Obter Conteúdo de URL** em **POST → Formulário**. Use **Adicionar novo campo → Arquivo** com a chave `item`.
4. Como valor de `item`, escolha **Entrada do Atalho**. Depois remova a antiga ação avulsa **Obter Área de Transferência**. Mantenha a opção do passo 2.
5. Em Fotos ou Arquivos, selecione um item e toque em **Compartilhar → Enviar ao PC**. Autorize a conexão. Cole no PC com **Ctrl + V**. Copie outra mensagem e teste o toque duplo. A representação de fotos e documentos depende do aplicativo de origem.

A Apple documenta [Mostrar ao Compartilhar](https://support.apple.com/pt-br/guide/shortcuts/apd163eb9f95/9.0/ios/26) e [a entrada quando não há conteúdo compartilhado](https://support.apple.com/en-euro/guide/shortcuts/apd8195f96d6/ios).

#### Receber do PC com três toques

1. Use **URL** com o link de recebimento `/c/`. O endereço antigo com `/r/` continua restrito ao último texto enviado.
2. Use **Obter Conteúdo de URL** em **GET**. Apague a ação amarela **Obter Texto** se houver.
3. Em **Copiar para Área de Transferência**, escolha a variável verde **Conteúdos do URL**.
4. Faça uma captura no PC, execute o atalho e cole no Notas. No primeiro uso, autorize a conexão.

Na primeira configuração, associe cada atalho em **Ajustes → Acessibilidade → Toque → Tocar Atrás**. Ao editar os atalhos existentes, mantenha as associações.

## Usar os mesmos gestos em dois PCs

Se usa só o desktop, pode deixar esta configuração para depois. Quando incluir o notebook, faça o pareamento e configure a reserva no iPhone. Os gestos continuam os mesmos. O Drive é opcional.

### Parear quando tiver os dois PCs

O desktop é o PC cujo endereço já está nos atalhos do iPhone. Instale ou atualize esta versão nos dois PCs antes de parear. Se o aplicativo já estiver rodando, escolha **Sair** no ícone da bandeja antes de reinstalar. Deixe os dois desbloqueados, com o aplicativo aberto e o Tailscale conectado à mesma conta do iPhone.

1. No notebook, abra **Preferências → Usar como segundo PC**. Escolha o desktop e clique em **Gerar código**.
2. No desktop, abra **Preferências → Escolher automaticamente**. Selecione o notebook, digite os oito dígitos em até cinco minutos e clique em **Parear**.
3. No desktop, abra **Configurar iPhone** e escaneie o primeiro QR com o iPhone.

### Reserva com os atalhos EPM

Para usar o notebook com o desktop desligado, crie uma única vez um atalho chamado **EPM Online**. Adicione só a ação [Tailscale → Find Devices](https://tailscale.com/docs/features/mac-ios-shortcuts#find-devices). Exija todos os filtros. Escolha **Name** igual à variável **Entrada do Atalho** e marque **Is Online**. Deixe a busca como resultado. Esse auxiliar recebe apenas o nome do desktop.

Com os dois PCs desbloqueados e pareados, marque **Já criei EPM Online** no Safari antes dos downloads. Isso seleciona a variante de reserva. Substitua os dois atalhos, mantenha os nomes e toque em **Configurar meus computadores**. Para voltar ao modo padrão, faça o mesmo com a opção desmarcada. Se o QR expirar, gere outro. Ao refazer o pareamento, repita a ativação. Os gestos permanecem associados.

### Reserva com os atalhos manuais

No Safari, abra **Configuração manual → Dois computadores** para ver os endereços de reserva.

O pareamento por si só funciona enquanto o desktop estiver acessível. Para usar o notebook sozinho, abra **Atalhos → …** no iPhone e siga estes passos em **Enviar ao PC** e depois em **Receber do PC**.

1. Antes da ação **URL** atual, insira [**Tailscale → Find Devices**](https://tailscale.com/docs/features/mac-ios-shortcuts#find-devices). Escolha **Todos** os filtros. Defina **Name** igual ao nome do desktop exibido em **Dois computadores** e marque **Is Online**.
2. Adicione a [ação **Se**](https://support.apple.com/guide/shortcuts/use-if-actions-apd83dcd1b51/ios). Escolha o resultado de **Find Devices** e a condição **tem qualquer valor**. Mova a ação **URL** original do desktop para entre **Se** e **Senão**.
3. Entre **Senão** e **Fim Se**, adicione outra ação **URL**. Cole o link do notebook para aquele atalho, conforme a tabela.
4. Deixe a única ação **Obter Conteúdo de URL** depois de **Fim Se**. No campo do endereço, selecione a variável **Resultado de Se**. Assim, apenas um dos computadores recebe o pedido do iPhone.

| Atalho | Link de reserva em Senão | O que manter depois de Fim Se |
| --- | --- | --- |
| Enviar ao PC | **Copiar envio do notebook** | **POST → Formulário → Arquivo**, chave `item` e valor **Entrada do Atalho** |
| Receber do PC | **Copiar recebimento do notebook** | **GET**, seguido de **Copiar Conteúdos do URL para Área de Transferência** |

Mantenha **Receber** no início de **Enviar ao PC** com a opção de obter a área de transferência quando não houver entrada. Isso preserva o menu Compartilhar e os dois toques. Ao terminar, copie uma mensagem de teste para substituir o link privado na área de transferência.

### Conferir o destino

- **Só o desktop online.** Os gestos usam o desktop.
- **Só o notebook online, com a reserva configurada.** O iPhone usa o endereço de reserva e fala diretamente com o notebook. Deixe o notebook desbloqueado para enviar ou receber.
- **Ambos online.** O iPhone chama o desktop. Ele consulta a atividade de teclado e mouse do notebook e escolhe o PC desbloqueado usado mais recentemente. O desktop tem preferência se a diferença for de até 250 ms ou se o notebook não responder à consulta. O modo automático recusa o pedido quando ambos estão bloqueados.

Teste com um texto diferente em cada PC. Use os três toques depois de usar cada computador e confira qual texto chegou. Depois, com o desktop offline no Tailscale, confira o envio e o recebimento pelo notebook.

O Tailscale pode demorar a atualizar o estado de conexão. Se o desktop ainda aparecer online depois de desligado ou se o aplicativo nele estiver fechado, o atalho poderá falhar. Aguarde a atualização ou reabra o aplicativo. Antes de tentar outra vez, confira se o item chegou. Uma transferência iniciada nunca é reenviada automaticamente ao outro PC.

Pareie apenas PCs pessoais de confiança. O desktop passa a poder ler e substituir a área de transferência do notebook desbloqueado. A chave de pareamento fica protegida pelo Windows. Os links de reserva são específicos do iPhone e do pareamento. Para revogá-los, escolha **Somente este PC** no notebook. Repita no desktop para desligar a consulta. Se refizer o pareamento, atualize os links de reserva nos dois atalhos.

## Limpeza do histórico

Em **Preferências → Limpeza automática**, escolha 7, 30 ou 90 dias. Confira a quantidade de itens que já atingiram esse prazo e confirme. A regra vale para itens antigos e futuros. A primeira verificação ocorre no próximo ciclo e as seguintes a cada hora enquanto o aplicativo estiver aberto. A limpeza começa desligada e a configuração é local. Exclusões são sincronizadas pelo Drive, inclusive com computadores que têm a limpeza desligada. Se configurar dois prazos, o mais curto pode remover os itens antes. Os arquivos originais fora das pastas administradas pelo aplicativo permanecem intactos.

## Acesso e privacidade

- O toque triplo lê a área de transferência atual do Windows sob demanda, sem gravá-la no histórico do aplicativo. O link é específico do dispositivo iOS. Evite usar o gesto com senhas copiadas. Para bloquear a leitura nos dois PCs, desmarque **Permitir toque triplo** no menu do ícone de cada um. O PC bloqueado também impede a leitura.
- Só envie conteúdo que pretende guardar. Textos ficam no histórico, inclusive no Drive quando configurado. O Drive recebe os itens sem criptografia adicional do aplicativo. Por padrão, o histórico não expira. Excluir na interface propaga a exclusão aos outros PCs sincronizados. A lixeira e as versões do Drive podem reter cópias.
- O aplicativo aceita apenas envios explícitos. O atalho depende da função de cópia do programa ativo. Alguns editores copiam a linha inteira se nada estiver selecionado, por isso selecione o trecho antes de enviar. O conteúdo enviado com dois toques substitui a área de transferência do Windows. Não abra arquivos desconhecidos. Para conteúdo sensível, considere também o histórico da área de transferência do Windows.
- A interface local usa a porta 41854 em loopback. O acesso remoto usa [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) na porta 41853, com HTTP dentro do túnel criptografado do Tailscale. O aplicativo confere o endereço de origem de dispositivos iOS e de computadores pareados da mesma conta e chaves privadas distintas para painel, envio e recebimento. A URL de cada atalho contém uma chave. Não envie URLs, QR codes ou capturas da configuração a outras pessoas.
- Para invalidar os links de um PC, encerre o aplicativo nesse PC e renomeie `%LOCALAPPDATA%\EnviarParaMim\acesso.bin` antes de reabri-lo. Os códigos são protegidos no Windows com DPAPI. O navegador mantém a chave do painel no armazenamento local do site. Se houver dois PCs pareados, revogue também a reserva em **Preferências → Somente este PC** no notebook e depois no desktop. Refaça o pareamento e a ativação se quiser voltar a usá-los.
- Os arquivos recebidos com dois toques também ficam em uma cópia local para permitir colar no Windows. Imagens de até 40 megapixels em formatos compatíveis ficam disponíveis para colar em editores. As demais ficam disponíveis como arquivo. O limite por texto é de 1 MiB. Os arquivos dependem do espaço disponível, da rede e da memória do navegador ao baixar. Para arquivos muito grandes, prefira [Taildrop](https://tailscale.com/docs/features/taildrop) ou o Drive. Se o PC estiver desligado, salve o arquivo diretamente no Drive fora da pasta gerenciada ou use o painel de um PC ligado.

## Inicialização e remoção

O instalador padrão não ativa o início automático. Para ativá-lo ao instalar, saia do aplicativo e execute o comando abaixo no PowerShell dentro da pasta extraída.

```powershell
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File .\Preparar.ps1 -Instalar -IniciarComWindows
```

Para retirar a inicialização automática, pressione **Win + R**, digite `shell:startup` e remova apenas o atalho **Enviar para mim**. Para desinstalar, saia pelo ícone, remova os atalhos da área de trabalho e de `shell:sendto` e a pasta `app` em `%LOCALAPPDATA%\EnviarParaMim`. Confira se existem dados pendentes antes de limpar o restante. A pasta no Drive é independente.

## Desenvolvimento

Para gerar o kit em uma extração limpa sem instalar, execute `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Preparar.ps1`. Para desenvolver, use Windows x64 e Python 3.12. Execute na raiz do projeto.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\ruff check .
.\.venv\Scripts\pyinstaller --noconfirm EnviarParaMim.spec
Copy-Item Instalar.ps1,Instalar.cmd,README.md dist
```

O diretório `dist` contém o kit para instalação. A distribuição pública usa o código com o instalador. As bibliotecas baixadas para a compilação têm licenças próprias. A pasta de dados local contém chaves e histórico privados.

