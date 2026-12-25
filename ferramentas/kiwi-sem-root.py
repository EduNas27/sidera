"""DENTRO do contêiner: o kernel do PC recusa etiquetas SELinux que a política dele não conhece (só o root de verdade pode).
Em vez de gravá-las nos arquivos, o mkfs.erofs as escreve direto na imagem, pela política da própria imagem."""
import os
import kiwi
p = os.path.dirname(kiwi.__file__)


def troca(arq, antes, depois):
    c = f"{p}/{arq}"
    t = open(c).read()
    if depois in t:
        return
    assert t.count(antes) == 1, f"{arq}: o KIWI mudou, reveja este ajuste"
    open(c, "w").write(t.replace(antes, depois))


troca("system/setup.py", "        log.info('Processing SELinux file security contexts')\n",
      "        log.info('SELinux: as etiquetas entram pelo mkfs.erofs')\n        return\n")
troca("filesystem/erofs.py", "        Command.run(\n            ['mkfs.erofs']\n            + call_args\n",
      "        Command.run(\n            ['mkfs.erofs', '--file-contexts=' + self.root_dir.rstrip('/')\n"
      "             + '/etc/selinux/targeted/contexts/files/file_contexts']\n            + call_args\n")
print("KIWI ajustado para rodar sem administrador")
