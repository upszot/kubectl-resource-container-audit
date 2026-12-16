#!/usr/bin/env python3
# krca/kubectl.py - Módulo para interacción con Kubernetes

import json
import shlex
import subprocess
from typing import Dict, List, Optional, Sequence, Tuple, Union

from .utils import normalize_memory_usage


class KubectlError(Exception):
    """Excepción personalizada para errores de kubectl"""
    pass


class KubectlClient:
    """Cliente para interactuar con kubectl"""

    DEFAULT_TIMEOUT = 60

    @staticmethod
    def execute(
        cmd: Union[Sequence[str], str],
        ignore_errors: bool = False,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> str:
        """
        Ejecuta un comando de kubectl sin shell y retorna la salida.

        Args:
            cmd: Lista de argumentos (o string, parseado con shlex.split)
            ignore_errors: Si True, no lanza excepción en errores
            timeout: Tiempo máximo de espera en segundos

        Returns:
            Salida del comando

        Raises:
            KubectlError: Si el comando falla y ignore_errors es False
        """
        argv = shlex.split(cmd) if isinstance(cmd, str) else list(cmd)
        try:
            result = subprocess.run(
                argv,
                shell=False,
                check=True,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
            )
            return result.stdout.strip()
        except FileNotFoundError:
            if ignore_errors:
                return ""
            raise KubectlError(
                "No se encontró el binario 'kubectl' en el PATH. "
                "Verifique que kubectl esté instalado y accesible."
            )
        except subprocess.TimeoutExpired:
            if ignore_errors:
                return ""
            raise KubectlError(
                f"Tiempo de espera agotado ({timeout}s) ejecutando: {' '.join(argv)}"
            )
        except subprocess.CalledProcessError as e:
            if ignore_errors:
                return ""
            error_msg = f"Error ejecutando comando: {' '.join(argv)}\n"
            error_msg += f"Código: {e.returncode}\n"
            error_msg += f"Error: {(e.stderr or '').strip()}"
            raise KubectlError(error_msg)

    @staticmethod
    def _base_cmd(
        context: Optional[str] = None,
        kubeconfig: Optional[str] = None,
    ) -> List[str]:
        """Construye el prefijo de comando kubectl con flags globales de conexión."""
        cmd = ["kubectl"]
        if kubeconfig:
            cmd.extend(["--kubeconfig", kubeconfig])
        if context:
            cmd.extend(["--context", context])
        return cmd

    @staticmethod
    def get_pods(
        namespace: Optional[str] = None,
        all_namespaces: bool = False,
        label_selector: Optional[str] = None,
        field_selector: Optional[str] = None,
        context: Optional[str] = None,
        kubeconfig: Optional[str] = None,
    ) -> Dict:
        """
        Obtiene la lista de pods en formato JSON.

        Args:
            namespace: Namespace específico (opcional)
            all_namespaces: Si True, obtiene pods de todos los namespaces
            label_selector: Label selector de Kubernetes (-l)
            field_selector: Field selector de Kubernetes (--field-selector)
            context: Contexto de kubeconfig (--context)
            kubeconfig: Ruta al archivo kubeconfig (--kubeconfig)

        Returns:
            Diccionario con la lista de pods en formato JSON
        """
        cmd = KubectlClient._base_cmd(context=context, kubeconfig=kubeconfig)
        cmd.extend(["get", "pods"])
        if all_namespaces:
            cmd.append("-A")
        else:
            ns = namespace or KubectlClient.get_current_namespace(
                context=context, kubeconfig=kubeconfig
            )
            cmd.extend(["-n", ns])
        if label_selector:
            cmd.extend(["-l", label_selector])
        if field_selector:
            cmd.extend(["--field-selector", field_selector])
        cmd.extend(["-o", "json"])
        output = KubectlClient.execute(cmd)
        return json.loads(output)

    @staticmethod
    def get_current_namespace(
        context: Optional[str] = None,
        kubeconfig: Optional[str] = None,
    ) -> str:
        """
        Obtiene el namespace actual del contexto.

        Returns:
            Nombre del namespace actual
        """
        cmd = KubectlClient._base_cmd(context=context, kubeconfig=kubeconfig)
        cmd.extend(["config", "view", "--minify", "-o", "jsonpath={..namespace}"])
        namespace = KubectlClient.execute(cmd, ignore_errors=True)
        return namespace if namespace else "default"

    @staticmethod
    def get_metrics(
        namespace: Optional[str] = None,
        all_namespaces: bool = False,
        label_selector: Optional[str] = None,
        context: Optional[str] = None,
        kubeconfig: Optional[str] = None,
    ) -> Dict[Tuple[str, str], Dict[str, Dict[str, str]]]:
        """
        Obtiene las métricas de uso de recursos con validación de formatos.

        Args:
            namespace: Namespace específico (opcional)
            all_namespaces: Si True, obtiene métricas de todos los namespaces
            label_selector: Label selector de Kubernetes (-l)
            context: Contexto de kubeconfig (--context)
            kubeconfig: Ruta al archivo kubeconfig (--kubeconfig)

        Returns:
            Diccionario indexado por (namespace, pod) -> contenedor -> métricas
        """
        try:
            cmd = KubectlClient._base_cmd(context=context, kubeconfig=kubeconfig)
            cmd.extend(["top", "pods", "--no-headers", "--containers"])
            effective_ns: Optional[str] = None
            if all_namespaces:
                cmd.append("-A")
            else:
                effective_ns = namespace or KubectlClient.get_current_namespace(
                    context=context, kubeconfig=kubeconfig
                )
                cmd.extend(["-n", effective_ns])
            if label_selector:
                cmd.extend(["-l", label_selector])

            output = KubectlClient.execute(cmd, ignore_errors=True)
            metrics: Dict[Tuple[str, str], Dict[str, Dict[str, str]]] = {}

            for line in output.splitlines():
                parts = line.split()
                if not parts:
                    continue

                if all_namespaces and len(parts) >= 5:
                    ns, pod, container = parts[0], parts[1], parts[2]
                    cpu, memory = parts[3], parts[4]
                elif not all_namespaces and len(parts) >= 4:
                    ns = effective_ns or "default"
                    pod, container = parts[0], parts[1]
                    cpu, memory = parts[2], parts[3]
                else:
                    continue

                memory = normalize_memory_usage(memory)

                pod_key = (ns, pod)
                if pod_key not in metrics:
                    metrics[pod_key] = {}

                metrics[pod_key][container] = {
                    "cpu": cpu,
                    "memory": memory,
                    "namespace": ns,
                }

            return metrics

        except KubectlError:
            return {}

    @staticmethod
    def _extract_container_status(container_status: Dict) -> Tuple[str, int]:
        """Extrae (estado, reinicios) desde un elemento de containerStatuses."""
        state = container_status.get("state", {})
        restart_count = container_status.get("restartCount", 0)

        if "running" in state:
            return "Running", restart_count
        if "waiting" in state:
            reason = state["waiting"].get("reason", "Unknown")
            return f"Waiting: {reason}", restart_count
        if "terminated" in state:
            reason = state["terminated"].get("reason", "Unknown")
            return f"Terminated: {reason}", restart_count

        return "Unknown", restart_count

    @staticmethod
    def get_container_status(pod: Dict, container_name: str) -> Tuple[str, int]:
        """
        Obtiene el estado y conteo de reinicios de un contenedor específico del pod.

        Si el contenedor aún no tiene estado en containerStatuses (por ejemplo,
        un pod Pending sin schedular), devuelve status.phase del pod.
        """
        status = pod.get("status", {})
        for container_status in status.get("containerStatuses", []) or []:
            if container_status.get("name") == container_name:
                return KubectlClient._extract_container_status(container_status)

        return status.get("phase") or "Unknown", 0

    @staticmethod
    def get_pod_status(pod: Dict) -> Tuple[str, int]:
        """
        Obtiene el estado y conteo de reinicios del primer contenedor del pod
        (con fallback a status.phase si no hay containerStatuses).
        """
        status = pod.get("status", {})
        container_statuses = status.get("containerStatuses", []) or []

        if not container_statuses:
            return status.get("phase") or "Unknown", 0

        return KubectlClient._extract_container_status(container_statuses[0])

    @staticmethod
    def get_node_info(pod: Dict) -> Tuple[str, str]:
        """
        Obtiene información del nodo donde está alojado el pod.

        Returns:
            Tupla con (node_ip, node_name)
        """
        try:
            node_ip = pod["status"]["hostIP"]
        except KeyError:
            node_ip = "<none>"

        try:
            node_name = pod["spec"]["nodeName"]
        except KeyError:
            node_name = "<none>"

        return node_ip, node_name

    @staticmethod
    def get_container_resources(pod: Dict) -> List[Dict]:
        """
        Extrae las configuraciones de recursos de los contenedores.

        Returns:
            Lista de diccionarios con recursos por contenedor
        """
        containers = []
        for container in pod["spec"].get("containers", []):
            resources = container.get("resources", {})
            limits = resources.get("limits", {})
            requests = resources.get("requests", {})

            containers.append({
                "name": container["name"],
                "req_cpu": requests.get("cpu", "<none>"),
                "req_mem": requests.get("memory", "<none>"),
                "lim_cpu": limits.get("cpu", "<none>"),
                "lim_mem": limits.get("memory", "<none>"),
            })

        return containers
