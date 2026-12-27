# Plano de Testes — Pioneiro Pro

## Instalação
- instalar o APK em Android físico;
- abrir o aplicativo pela primeira vez;
- concluir o onboarding;
- fechar e reabrir o aplicativo;
- confirmar persistência dos dados.

## Atividades
- iniciar, pausar e zerar o cronômetro;
- converter o cronômetro em registro;
- criar registro manual;
- editar registro;
- excluir registro;
- pesquisar e filtrar histórico.

## Metas
- alterar meta mensal;
- alterar meta anual;
- confirmar atualização no dashboard e relatórios.

## Estudantes
- criar estudante;
- editar perfil;
- pesquisar;
- filtrar por status;
- registrar compromisso associado;
- conferir histórico;
- excluir estudante.

## Agenda
- criar estudo;
- criar revisita;
- editar data e horário;
- escolher antecedência do lembrete;
- marcar como concluído;
- excluir compromisso.

## Dados
- criar backup;
- adicionar novos dados;
- restaurar o backup;
- confirmar restauração completa;
- exportar CSV;
- abrir CSV em Excel/Google Sheets;
- exportar resumo TXT.

## Interface
- tema claro;
- tema escuro;
- orientação e tamanhos diferentes de tela;
- teclado aberto em formulários;
- rolagem em telas longas.

## iOS
Repetir os fluxos acima em iPhone/iPad assim que houver ambiente de teste com Apple Developer/TestFlight.

- validar instalação e atualização sem perda do SQLite;
- validar Face ID/Touch ID quando habilitado e retorno do segundo plano;
- testar localização autorizada, negada, desligada e revogada nos Ajustes;
- testar cadastro de localização, agenda e ação Como chegar;
- testar backup/restauração e exportação pelo compartilhamento do sistema;
- testar teclado, áreas seguras e navegação em telas pequenas;
- verificar lembretes e avisos internos;
- validar geofencing e notificações locais em segundo plano no iOS, incluindo autorização negada/revogada, limite de 20 regiões, desativação, bloqueio do aplicativo e reinicialização;
- testar cooldown de duas horas e confirmar que a notificação não mostra dados pessoais na tela bloqueada.

A aprovação dos builds de simulador e archive sem assinatura não substitui estes testes físicos.

