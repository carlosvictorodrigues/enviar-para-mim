# Enviar para mim

Envie textos, imagens e arquivos entre o iPhone e um PC Windows. Abra o histórico pelo navegador. Use o mesmo Google Drive em dois computadores para compartilhar o histórico.

## No dia a dia

- **iPhone para PC**. Cole um texto e toque em **Enviar**. Use **Ctrl + V** no computador. A opção **Arquivos** envia fotos e documentos. O painel também aceita imagens coladas quando o navegador fornece a imagem.
- **PC para iPhone**. Selecione um texto no Windows e pressione **Ctrl + Alt + C** uma vez. O atalho copia a seleção e a envia. Use o toque triplo configurado para **Receber do PC** e cole. Para enviar uma imagem ou arquivo já copiado, use **Enviar o que já copiei** no menu da bandeja. Outra opção é abrir o painel no iPhone e tocar em **Copiar** ou **Baixar**. A página aberta consulta as novidades automaticamente.
- **Painel**. Cole uma ou mais imagens, remova as que quiser e pressione **Ctrl + Enter** ou **Enviar**. Imagem e texto aparecem como itens separados. Para ver uma imagem maior, toque na miniatura. A prévia automática cobre formatos comuns de até 8 MiB. Use **Baixar** para obter o arquivo original recebido pelo app.
- **Explorador do Windows**. Selecione arquivos, clique com o botão direito e escolha **Enviar para → Enviar para mim**. No Windows 11, talvez seja necessário abrir **Mostrar mais opções**.
- Fechar a aba mantém o receptor na bandeja. **Sair** no menu do ícone encerra o receptor. O computador de destino precisa estar ligado, conectado e com o usuário logado.

## Configuração inicial

1. Instale o [Tailscale no Windows](https://tailscale.com/download/windows) e [no iPhone](https://tailscale.com/docs/install/ios). Use a mesma conta pessoal, permita a configuração VPN no iOS e deixe ambos conectados. Não precisa selecionar nó de saída nem ativar o compartilhamento Taildrop. Se o nome do computador não resolver, verifique [MagicDNS](https://tailscale.com/docs/features/magicdns).
2. Extraia o ZIP inteiro em uma pasta. Execute **Instalar.cmd**. O pacote de teste não tem assinatura digital. Use apenas uma cópia de procedência conhecida. O aplicativo roda na conta do usuário, sem instalação de serviço próprio.
3. Para sincronizar, selecione uma pasta privada como **Meu Drive** no [Drive para computador](https://support.google.com/drive/answer/10838124?hl=pt-BR). O aplicativo cria a subpasta **Enviar para mim**. Cancelar usa armazenamento local na primeira instalação. Em uma atualização, mantém a escolha anterior.
4. No computador, abra **Enviar para mim → Configurar iPhone**. Escaneie o primeiro QR com a câmera do celular. Abra no Safari em aba comum, fora da navegação privada.
5. No Safari, use **Compartilhar → Adicionar à Tela de Início**. Deixe **Abrir como App da Web** desligado, se disponível, para reutilizar o acesso salvo no Safari. Se perder o acesso, escaneie o QR novamente no mesmo navegador. O endereço limpo sozinho não autoriza um aparelho novo.
6. Para outro PC, repita a instalação escolhendo a mesma pasta do Drive e escaneie o QR desse PC. Salve cada atalho com o nome do computador. Cada painel depende do PC correspondente. O Drive sincroniza o histórico em segundo plano e pode demorar. O texto enviado pelo iPhone altera a área de transferência somente do PC escolhido.

O [Tailscale mantém a VPN ativa por padrão](https://tailscale.com/docs/features/client/ios-vpn-on-demand) enquanto estiver ligado. Se você tiver regras personalizadas, confira **Perfil → VPN On Demand** e use **Always** em Wi-Fi e Cellular para conexão contínua. Não abra portas no roteador. Não use Funnel.

## Texto do WhatsApp com dois toques

Para pular a abertura do painel, expanda **Enviar texto com dois toques no iPhone** em **Configurar iPhone**. O segundo QR tem um endereço de envio individual. Copie o link e siga as instruções na tela para criar o atalho no iOS. A ação **Obter Conteúdo de URL** usa POST, com o campo de texto JSON chamado `texto` preenchido pela variável **Área de Transferência**.

Execute uma vez para conceder as permissões. Em **Ajustes → Acessibilidade → Toque → Tocar Atrás → Toque Duplo**, escolha o atalho. Depois, copie a mensagem no WhatsApp, toque duas vezes nas costas do aparelho e cole no PC. O terceiro QR serve para buscar o último texto que aquele PC enviou. Depois de configurar o atalho **Receber do PC**, escolha-o em **Ajustes → Acessibilidade → Toque → Tocar Atrás → Toque Triplo**.

## Acesso e privacidade

- Só envie conteúdo que pretende guardar. Textos ficam no histórico, inclusive no Drive quando configurado. O Drive recebe os itens sem criptografia adicional do aplicativo. O histórico não expira automaticamente. Excluir na interface propaga a exclusão aos outros PCs sincronizados. A lixeira e as versões do Drive podem reter cópias.
- O aplicativo aceita apenas envios explícitos. O atalho depende da função de cópia do programa ativo. Alguns editores copiam a linha inteira se nada estiver selecionado, por isso selecione o trecho antes de enviar. Texto recebido do iPhone substitui a área de transferência do Windows. Não abra arquivos desconhecidos. Para conteúdo sensível, considere também o histórico da área de transferência do Windows.
- A interface local usa a porta 41854 em loopback. O acesso remoto usa [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) na porta 41853, com HTTP dentro do túnel criptografado do Tailscale. O aplicativo confere o endereço de origem de dispositivos iOS da mesma conta e chaves privadas distintas para painel, envio e recebimento. A URL de cada atalho contém uma chave. Não envie URLs, QR codes ou capturas da configuração a outras pessoas.
- Para invalidar todos os QR codes, encerre o aplicativo e renomeie `%LOCALAPPDATA%\EnviarParaMim\acesso.bin` antes de reabri-lo. Os códigos são protegidos no Windows com DPAPI. O navegador mantém a chave do painel no armazenamento local do site.
- O limite por texto é de 1 MiB. Os arquivos dependem do espaço disponível, da rede e da memória do navegador ao baixar. Para arquivos muito grandes, prefira [Taildrop](https://tailscale.com/docs/features/taildrop) ou o Drive. Se o PC estiver desligado, salve o arquivo diretamente no Drive fora da pasta gerenciada ou use o painel de um PC ligado.

## Inicialização e remoção

A instalação manual pelo comando abaixo habilita início automático. Saia do aplicativo antes de reinstalar.

```powershell
.\Instalar.ps1 -EscolherDrive -IniciarComWindows
```

Para retirar a inicialização automática, pressione **Win + R**, digite `shell:startup` e remova apenas o atalho **Enviar para mim**. Para desinstalar, saia pelo ícone, remova os atalhos da área de trabalho e de `shell:sendto` e a pasta `app` em `%LOCALAPPDATA%\EnviarParaMim`. Confira se existem dados pendentes antes de limpar o restante. A pasta no Drive é independente.

## Desenvolvimento

Use Windows x64 e Python 3.12. Execute na raiz do projeto.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\ruff check .
.\.venv\Scripts\pyinstaller --noconfirm EnviarParaMim.spec
Copy-Item Instalar.ps1,Instalar.cmd,README.md dist
```

O diretório `dist` contém o kit para instalação. Compartilhe apenas o kit ou o código. A pasta de dados local contém chaves e histórico privados.

