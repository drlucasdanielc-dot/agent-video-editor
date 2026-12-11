"""A notificação do Windows quando um trabalho longo do app termina. Só o servidor a liga (`LIGADO`)."""
import os
import subprocess

LIGADO = False
# o título e o texto vão por variáveis de ambiente: nada do que vem de um projeto entra no comando
_SCRIPT = r'''
$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$t = $x.GetElementsByTagName('text')
$null = $t.Item(0).AppendChild($x.CreateTextNode($env:AVISO_TITULO))
$null = $t.Item(1).AppendChild($x.CreateTextNode($env:AVISO_TEXTO))
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($x))
'''


def avisar(titulo: str, texto: str) -> None:
    if not LIGADO or os.name != 'nt':
        return
    try:
        subprocess.Popen(['powershell', '-NoProfile', '-NonInteractive', '-Command', _SCRIPT],
                         env={**os.environ, 'AVISO_TITULO': titulo, 'AVISO_TEXTO': texto[:200]},
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except OSError as e:  # sem aviso, o trabalho segue
        print(f'Aviso não saiu: {e}', flush=True)
