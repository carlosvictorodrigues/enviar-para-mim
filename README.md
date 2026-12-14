# Enviar para mim

Envie textos, imagens e arquivos entre o iPhone e um PC Windows. Abra o histórico pelo navegador. Use o mesmo Google Drive em dois computadores para compartilhar o histórico.

## No dia a dia

- **Dois toques no iPhone** enviam o que você copiou para o PC e para o histórico. Use **Ctrl + V** em um editor, em um aplicativo de imagens ou numa pasta do Explorador.
- **Três toques no iPhone** buscam o que está copiado no PC desbloqueado naquele momento. Use **Ctrl + C** para texto ou arquivos e **Win + Shift + S** para um print. Cole no iPhone. Selecione uma pasta do app Arquivos para colar documentos. Vários arquivos locais copiados juntos no Windows chegam em um ZIP. Pastas precisam ser compactadas primeiro.
- **Ctrl + Alt + C** no PC copia a seleção de texto e também a salva no histórico. Para guardar uma imagem ou um arquivo que já está copiado, use **Enviar o que já copiei** no menu da bandeja.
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

## Atalhos e menu Compartilhar

No PC, abra **Configurar iPhone**. Leia o primeiro QR com a câmera e abra o painel no Safari. A janela de configuração permite **Copiar envio** e **Copiar recebimento** e abrir o app Atalhos. Copie um endereço de cada vez e cole na ação **URL** correspondente. A configuração rápida é de uso único e expira em 10 minutos. Para reabrir, gere outro QR no PC. Os links individuais dos atalhos continuam funcionando. Mantenha-os em segredo.

### Enviar ao PC com dois toques ou pelo menu Compartilhar

Se os dois toques já funcionam, mantenha o endereço, o método e o gesto. Edite o atalho original em **Atalhos → …**.

1. Toque no botão **ⓘ** e ative **Mostrar ao Compartilhar**. No bloco **Receber**, mantenha qualquer tipo de entrada.
2. Na linha sobre falta de entrada, toque em **Continuar → Obter Área de Transferência**. Essa opção mantém os dois toques.
3. Confira as ações **URL** com o endereço de envio `/s/` e **Obter Conteúdo de URL** em **POST → Formulário**. Use **Adicionar novo campo → Arquivo** com a chave `item`.
4. Como valor de `item`, escolha **Entrada do Atalho**. Depois remova a antiga ação avulsa **Obter Área de Transferência**. Mantenha a opção do passo 2.
5. Em Fotos ou Arquivos, selecione um item e toque em **Compartilhar → Enviar ao PC**. Autorize a conexão. Cole no PC com **Ctrl + V**. Copie outra mensagem e teste o toque duplo. A representação de fotos e documentos depende do aplicativo de origem.

A Apple documenta [Mostrar ao Compartilhar](https://support.apple.com/pt-br/guide/shortcuts/apd163eb9f95/9.0/ios/26) e [a entrada quando não há conteúdo compartilhado](https://support.apple.com/en-euro/guide/shortcuts/apd8195f96d6/ios).

### Receber do PC com três toques

1. Use **URL** com o link de recebimento `/c/`. O endereço antigo com `/r/` continua restrito ao último texto enviado.
2. Use **Obter Conteúdo de URL** em **GET**. Apague a ação amarela **Obter Texto** se houver.
3. Em **Copiar para Área de Transferência**, escolha a variável verde **Conteúdos do URL**.
4. Faça uma captura no PC, execute o atalho e cole no Notas. No primeiro uso, autorize a conexão.

Na primeira configuração, associe cada atalho em **Ajustes → Acessibilidade → Toque → Tocar Atrás**. Ao editar os atalhos existentes, mantenha as associações.

## Usar o mesmo par de gestos para dois PCs

Instale esta versão nos dois computadores. Deixe o Tailscale ativo na mesma conta. Escolha como principal o PC do endereço já salvo no iPhone. Ele precisa estar ligado, conectado e com o receptor aberto, mesmo quando o outro PC for o destino. O pareamento é opcional e independente do Drive.

1. No notebook, abra **Preferências → Usar como segundo PC**. Escolha o desktop e clique em **Gerar código**.
2. No desktop, abra **Preferências → Escolher automaticamente**. Selecione o notebook, digite os oito dígitos em até cinco minutos e clique em **Parear**.
3. Use os gestos normalmente. Para conferir, copie textos diferentes em cada PC e teste o toque triplo depois de usar cada um.

O principal consulta a atividade de teclado e mouse do segundo PC pelo Tailscale quando o atalho é usado. Entre PCs desbloqueados, vence o mais recente. Em empate de até 250 ms, prevalece o principal. Se o outro estiver bloqueado, offline ou não responder à consulta, o principal desbloqueado atende. Se ambos estiverem bloqueados, o modo automático recusa o pedido. Depois de começar a transferência, o receptor nunca reenvia para outro PC. Essa escolha se aplica aos atalhos de envio e recebimento atuais, inclusive pelo menu Compartilhar. O painel segue vinculado ao endereço aberto.

Pareie apenas PCs pessoais de confiança. O pareamento autoriza o principal a ler e substituir a área de transferência do segundo PC desbloqueado. A chave de pareamento fica protegida pelo Windows em cada máquina. Para revogar o acesso, escolha **Somente este PC** no segundo computador. Repita no principal para desligar a consulta.

## Limpeza do histórico

Em **Preferências → Limpeza automática**, escolha 7, 30 ou 90 dias. Confira a quantidade de itens que já atingiram esse prazo e confirme. A regra vale para itens antigos e futuros. A primeira verificação ocorre no próximo ciclo e as seguintes a cada hora enquanto o aplicativo estiver aberto. A limpeza começa desligada e a configuração é local. Exclusões são sincronizadas pelo Drive, inclusive com computadores que têm a limpeza desligada. Se configurar dois prazos, o mais curto pode remover os itens antes. Os arquivos originais fora das pastas administradas pelo aplicativo permanecem intactos.

## Acesso e privacidade

- O toque triplo lê a área de transferência atual do Windows sob demanda, sem gravá-la no histórico do aplicativo. O link é específico do dispositivo iOS. Evite usar o gesto com senhas copiadas. Para bloquear a leitura, desmarque **Permitir toque triplo** no menu do ícone. O PC bloqueado também impede a leitura.
- Só envie conteúdo que pretende guardar. Textos ficam no histórico, inclusive no Drive quando configurado. O Drive recebe os itens sem criptografia adicional do aplicativo. Por padrão, o histórico não expira. Excluir na interface propaga a exclusão aos outros PCs sincronizados. A lixeira e as versões do Drive podem reter cópias.
- O aplicativo aceita apenas envios explícitos. O atalho depende da função de cópia do programa ativo. Alguns editores copiam a linha inteira se nada estiver selecionado, por isso selecione o trecho antes de enviar. O conteúdo enviado com dois toques substitui a área de transferência do Windows. Não abra arquivos desconhecidos. Para conteúdo sensível, considere também o histórico da área de transferência do Windows.
- A interface local usa a porta 41854 em loopback. O acesso remoto usa [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) na porta 41853, com HTTP dentro do túnel criptografado do Tailscale. O aplicativo confere o endereço de origem de dispositivos iOS e de computadores pareados da mesma conta e chaves privadas distintas para painel, envio e recebimento. A URL de cada atalho contém uma chave. Não envie URLs, QR codes ou capturas da configuração a outras pessoas.
- Para invalidar todos os QR codes, encerre o aplicativo e renomeie `%LOCALAPPDATA%\EnviarParaMim\acesso.bin` antes de reabri-lo. Os códigos são protegidos no Windows com DPAPI. O navegador mantém a chave do painel no armazenamento local do site.
- Os arquivos recebidos com dois toques também ficam em uma cópia local para permitir colar no Windows. Imagens de até 40 megapixels em formatos compatíveis ficam disponíveis para colar em editores. As demais ficam disponíveis como arquivo. O limite por texto é de 1 MiB. Os arquivos dependem do espaço disponível, da rede e da memória do navegador ao baixar. Para arquivos muito grandes, prefira [Taildrop](https://tailscale.com/docs/features/taildrop) ou o Drive. Se o PC estiver desligado, salve o arquivo diretamente no Drive fora da pasta gerenciada ou use o painel de um PC ligado.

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

