# Publicação Mobile — Pioneiro Pro

## Identidade atual

- Produto: **Pioneiro Pro**
- Pacote Python: `pioneiro_pro_mobile`
- Bundle/Application ID: `br.com.pioneiropro.app`
- Android mínimo: API 24
- Interface: Flet
- Dados locais: SQLite

> O bundle ID deve ser tratado como definitivo antes da primeira publicação nas lojas.

## Builds de teste

O workflow **Mobile Build** gera automaticamente:

- APK Android;
- AAB Android;
- aplicativo para iOS Simulator;
- archive iOS sem assinatura (validação de compilação para iPhone/iPad físico, não instalável).

O workflow também executa em pull requests para validar as duas plataformas antes do merge. A release permanece separada e não publica um IPA sem assinatura.

Os arquivos ficam disponíveis como artifacts na execução do GitHub Actions.

## Android — distribuição interna

O APK gerado pode ser instalado diretamente em um aparelho Android para testes.

## Google Play

Para publicação em produção:

1. Criar a conta no Google Play Console.
2. Criar uma chave de assinatura de produção.
3. Guardar a chave e senhas fora do repositório.
4. Configurar os segredos no GitHub Actions ou realizar o build local assinado.
5. Gerar o AAB assinado.
6. Criar a ficha do aplicativo, política de privacidade e classificação indicativa.
7. Enviar primeiro para teste interno.
8. Validar e promover para produção.

Nunca versionar arquivos de keystore ou senhas no Git.

## iOS

O pipeline valida o simulador e a compilação de um archive sem assinatura para dispositivo físico. Nenhuma dessas etapas substitui o teste em iPhone/iPad real. A biometria tem uma descrição de uso do Face ID no Info.plist. A integração de geofencing e notificações locais foi estendida ao iOS; precisa de validação no CI e em aparelhos físicos. O limite de regiões é 20 no iOS e 100 no Android.

Para gerar um IPA distribuível:

1. Ter uma conta ativa no Apple Developer Program.
2. Registrar o Bundle ID `br.com.pioneiropro.app`.
3. Criar certificados e perfis de provisionamento.
4. Configurar assinatura no ambiente macOS/Xcode.
5. Executar o build IPA.
6. Enviar para App Store Connect.
7. Testar via TestFlight.
8. Submeter para revisão.

Um IPA assinado não pode ser produzido apenas com o código-fonte: a Apple exige credenciais e assinatura vinculadas à conta do desenvolvedor.

## Builds locais

Android:

```bash
flet build apk
flet build aab
```

iOS Simulator:

```bash
flet build ios-simulator
```

IPA, em macOS devidamente configurado:

```bash
flet build ipa
```

## Testes no Mac antes da assinatura

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
flutter doctor -v
flet build ios-simulator --no-rich-output --yes
python scripts/patch_native_geofencing.py build/flutter --ios
cd build/flutter
flutter pub get
flutter build ios --simulator --debug
```

Abra um simulador pelo Xcode e instale o `.app` gerado. Para validar um iPhone físico, configure a assinatura com a conta Apple e use um build de desenvolvimento ou TestFlight. Não confunda o archive sem assinatura do CI com um IPA distribuível. Mantenha o Bundle ID existente e nunca envie certificados, senhas ou perfis de provisionamento ao Git.

## Checklist antes da loja

- [ ] Nome definitivo do aplicativo
- [ ] Bundle ID confirmado
- [ ] Ícone revisado
- [ ] Splash revisado
- [ ] Política de privacidade com contato
- [ ] Teste em aparelhos Android físicos
- [ ] Teste em iPhone/iPad
- [ ] Teste de backup e restauração
- [ ] Teste de migração de banco
- [ ] Conta Google Play
- [ ] Conta Apple Developer
- [ ] Chaves/certificados de produção
