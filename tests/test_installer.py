import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL_SH = REPO_ROOT / "install.sh"


class TestInstallerPermissions(unittest.TestCase):
    def _mode(self, path: Path) -> int:
        return stat.S_IMODE(os.stat(path).st_mode)

    def test_install_under_strict_umask_0077_sets_minimal_world_readable_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp) / "opt" / "krca"
            bin_dir = Path(tmp) / "bin"
            expected_version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()

            env = os.environ.copy()
            env["KRCA_PYTHON"] = sys.executable

            res = subprocess.run(
                [
                    "bash",
                    "-c",
                    'umask 0077 && "$1" --source "$2" --no-deps --prefix "$3" --bin-dir "$4"',
                    "--",
                    str(INSTALL_SH),
                    str(REPO_ROOT),
                    str(prefix),
                    str(bin_dir),
                ],
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(res.returncode, 0, f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}")

            # Directorios: 755 (traversables por usuarios no-root)
            self.assertEqual(self._mode(prefix), 0o755)
            self.assertEqual(self._mode(bin_dir), 0o755)
            self.assertEqual(self._mode(prefix / "krca"), 0o755)
            self.assertEqual(self._mode(prefix / "scripts"), 0o755)

            # Archivos de datos/código: 644 (legibles por todos, SIN +x)
            for rel in ("VERSION", "README.md", "requirements.txt", "krca/__init__.py", "krca/styles.css"):
                mode = self._mode(prefix / rel)
                self.assertEqual(mode, 0o644, f"{rel} quedó con modo {oct(mode)}")

            # Scripts ejecutables: 755
            for rel in ("scripts/krca", "scripts/krca-wrapper.sh"):
                mode = self._mode(prefix / rel)
                self.assertEqual(mode, 0o755, f"{rel} quedó con modo {oct(mode)}")

            # El comando instalado responde la versión esperada (en modo --no-deps
            # agregamos la ruta de tabulate a PYTHONPATH por si está en user-site,
            # ya que krca-wrapper.sh fija PYTHONNOUSERSITE=1).
            import tabulate as _tabulate

            cmd_env = env.copy()
            tabulate_site = str(Path(_tabulate.__file__).resolve().parent.parent)
            cmd_env["PYTHONPATH"] = tabulate_site
            cmd = subprocess.run(
                [str(bin_dir / "kubectl-krca"), "--version"],
                env=cmd_env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(cmd.returncode, 0, f"stdout:\n{cmd.stdout}\nstderr:\n{cmd.stderr}")
            self.assertIn(f"v{expected_version}", cmd.stdout)

    def test_reinstall_repairs_existing_700_venv_without_marking_py_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp) / "krca"
            bin_dir = Path(tmp) / "bin"

            # Simular una instalación previa dañada por umask 0077 (venv en 700/600)
            venv_bin = prefix / "venv" / "bin"
            venv_site = prefix / "venv" / "lib" / "python3.12" / "site-packages" / "tabulate"
            venv_bin.mkdir(parents=True)
            venv_site.mkdir(parents=True)

            # Symlink al python real + un script ejecutable 700 + un .py 600
            os.symlink(sys.executable, venv_bin / "python3")
            helper_bin = venv_bin / "tabulate-cli"
            helper_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            os.chmod(helper_bin, 0o700)

            py_file = venv_site / "__init__.py"
            py_file.write_text("tabulate = lambda *a, **k: ''\n", encoding="utf-8")
            os.chmod(py_file, 0o600)

            os.chmod(prefix, 0o700)
            os.chmod(prefix / "venv", 0o700)
            os.chmod(venv_bin, 0o700)
            os.chmod(venv_site, 0o700)

            env = os.environ.copy()
            env["KRCA_PYTHON"] = sys.executable

            res = subprocess.run(
                [
                    "bash",
                    "-c",
                    'umask 0077 && "$1" --source "$2" --no-deps --prefix "$3" --bin-dir "$4"',
                    "--",
                    str(INSTALL_SH),
                    str(REPO_ROOT),
                    str(prefix),
                    str(bin_dir),
                ],
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(res.returncode, 0, f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}")

            # Directorios del venv reparados a 755
            self.assertEqual(self._mode(prefix / "venv"), 0o755)
            self.assertEqual(self._mode(venv_bin), 0o755)
            self.assertEqual(self._mode(venv_site), 0o755)

            # Ejecutable en venv/bin reparado con o+rx (755)
            self.assertEqual(self._mode(helper_bin), 0o755)

            # Archivo .py reparado a 644 (legible por todos, SIN bit de ejecución)
            py_mode = self._mode(py_file)
            self.assertEqual(py_mode, 0o644, f"__init__.py quedó con {oct(py_mode)}")

    def test_doctor_detects_restrictive_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp) / "krca"
            bin_dir = Path(tmp) / "bin"

            env = os.environ.copy()
            env["KRCA_PYTHON"] = sys.executable
            env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"

            subprocess.run(
                [
                    str(INSTALL_SH),
                    "--source",
                    str(REPO_ROOT),
                    "--no-deps",
                    "--prefix",
                    str(prefix),
                    "--bin-dir",
                    str(bin_dir),
                ],
                env=env,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            # Romper permiso de VERSION a 600 y verificar que --doctor lo reporta
            os.chmod(prefix / "VERSION", 0o600)
            doctor = subprocess.run(
                [
                    str(INSTALL_SH),
                    "--doctor",
                    "--prefix",
                    str(prefix),
                    "--bin-dir",
                    str(bin_dir),
                ],
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertNotEqual(doctor.returncode, 0)
            self.assertIn("Permisos restrictivos", doctor.stderr)


if __name__ == "__main__":
    unittest.main()
