#!/usr/bin/env python3
import tkinter as tk
from tkinter import ttk
import os, glob, subprocess, csv, re
from datetime import datetime

def detectar_nomes_hardware():
    # Nome da CPU via /proc/cpuinfo
    cpu_nome = "Processador (CPU)"
    try:
        with open("/proc/cpuinfo") as f:
            for linha in f:
                if "model name" in linha:
                    raw = linha.split(":", 1)[1].strip()
                    cpu_nome = re.sub(r'\s+', ' ', raw).replace("(R)", "").replace("(TM)", "")
                    break
    except Exception:
        pass

    # Capacidade total de RAM
    ram_nome = "Memória RAM"
    try:
        with open("/proc/meminfo") as f:
            for linha in f:
                if "MemTotal" in linha:
                    gb = round(int(linha.split()[1]) / 1048576.0)
                    ram_nome = f"Memória RAM ({gb} GB)"
                    break
    except Exception:
        pass

    # Nome da GPU (tenta NVIDIA primeiro, depois lspci para AMD/Intel)
    gpu_nome, tipo_gpu = "Placa de Vídeo (GPU)", "NONE"
    try:
        out = subprocess.check_output(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], text=True, stderr=subprocess.DEVNULL).strip()
        if out:
            gpu_nome, tipo_gpu = out.splitlines()[0].strip(), "NVIDIA"
    except Exception:
        try:
            out = subprocess.check_output("lspci | grep -iE 'vga|3d|display'", shell=True, text=True).strip()
            if out:
                m = re.search(r':\s*(.+)', out.splitlines()[0])
                gpu_nome = m.group(1).strip() if m else "GPU Integrada/AMD"
                tipo_gpu = "AMD_INTEL"
        except Exception:
            pass

    # Modelo do SSD NVMe ou Disco principal
    ssd_nome = "Armazenamento (SSD/NVMe)"
    try:
        for p in sorted(glob.glob("/sys/class/nvme/nvme*/model")):
            with open(p) as f:
                ssd_nome = f"SSD NVMe — {f.read().strip()}"
                break
    except Exception:
        pass

    return cpu_nome, ram_nome, gpu_nome, tipo_gpu, ssd_nome

def achar_hwmon(chips, arquivo="temp1_input"):
    for chip in chips:
        for path in glob.glob("/sys/class/hwmon/hwmon*/name"):
            try:
                with open(path) as f:
                    if chip in f.read().strip().lower():
                        cand = path.replace("name", arquivo)
                        if os.path.exists(cand):
                            return cand
            except Exception:
                pass
    return None

HWMON_CPU = achar_hwmon(["k10temp", "coretemp", "zenpower", "acpitz"])
HWMON_SSD = achar_hwmon(["nvme", "drivetemp"])
HWMON_GPU_ALT = achar_hwmon(["amdgpu", "radeon", "i915"])

def ler_temp(caminho):
    try:
        with open(caminho) as f:
            return round(int(f.read().strip()) / 1000.0, 1)
    except Exception:
        return 0.0

def ler_cpu_ticks():
    with open("/proc/stat") as f:
        partes = [float(x) for x in f.readline().split()[1:9]]
    return sum(partes), partes[3] + partes[4]

def ler_ram():
    info = {}
    with open("/proc/meminfo") as f:
        for linha in f:
            k, v = linha.split(":")
            info[k] = int(v.strip().split()[0])
    total_gb = info["MemTotal"] / 1048576.0
    usada_gb = (info["MemTotal"] - info["MemAvailable"]) / 1048576.0
    return round(usada_gb, 2), round(total_gb, 1), round((usada_gb / total_gb) * 100.0, 1)

def ler_gpu(tipo_gpu):
    if tipo_gpu == "NVIDIA":
        try:
            cmd = ["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw,clocks.gr,clocks.mem", "--format=csv,noheader,nounits"]
            out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()
            vals = [float(x.strip()) for x in out.split(",")]
            return {"temp": vals[0], "uso": vals[1], "vram_u": int(vals[2]), "vram_t": int(vals[3]), "watts": vals[4], "clock": int(vals[5]), "mem_clock": int(vals[6])}
        except Exception:
            pass
    # Fallback para GPUs AMD / Intel via sysfs
    temp_alt = ler_temp(HWMON_GPU_ALT)
    uso_alt = 0.0
    try:
        for p in glob.glob("/sys/class/drm/card*/device/gpu_busy_percent"):
            with open(p) as f:
                uso_alt = float(f.read().strip())
                break
    except Exception:
        pass
    return {"temp": temp_alt, "uso": uso_alt, "vram_u": 0, "vram_t": 0, "watts": 0.0, "clock": 0, "mem_clock": 0}

class MonitorHardwareApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Hardware Monitor & Logger")
        self.root.configure(bg="#181a20")
        self.gravando = True
        self.modo_gamer = False
        self.cpu_nome, self.ram_nome, self.gpu_nome, self.tipo_gpu, self.ssd_nome = detectar_nomes_hardware()
        self.maximos = {"cpu_t": 0.0, "cpu_u": 0.0, "gpu_t": 0.0, "gpu_u": 0.0, "watts": 0.0, "clock": 0, "ssd_t": 0.0}
        self.tot1, self.idle1 = ler_cpu_ticks()
        os.makedirs(os.path.expanduser("~/Relatorios_PC"), exist_ok=True)
        self.iniciar_novo_csv()

        style = ttk.Style()
        style.theme_use("clam")
        for nome, cor in [("Verde", "#2ecc71"), ("Amarelo", "#f1c40f"), ("Vermelho", "#e74c3c")]:
            style.configure(f"{nome}.Horizontal.TProgressbar", troughcolor="#282c34", background=cor, bordercolor="#181a20", lightcolor=cor, darkcolor=cor)

        self.frame_completo = tk.Frame(root, bg="#181a20")
        header = tk.Frame(self.frame_completo, bg="#21252b", pady=6, padx=12)
        header.pack(fill="x")
        tk.Label(header, text="HARDWARE MONITOR & LOGGER", font=("Sans", 10, "bold"), fg="#61afef", bg="#21252b").pack(side="left")
        tk.Button(header, text="🎮 Modo Gamer", command=self.ativar_modo_gamer, bg="#61afef", fg="#181a20", relief="flat", padx=8, pady=2, font=("Sans", 8, "bold")).pack(side="right")

        toolbar = tk.Frame(self.frame_completo, bg="#282c34", pady=5, padx=12)
        toolbar.pack(fill="x")
        tk.Button(toolbar, text="↺ Zerar Picos", command=self.zerar_picos, bg="#3e4451", fg="white", relief="flat", padx=8, pady=2, font=("Sans", 8, "bold")).pack(side="left", padx=(0, 5))
        self.btn_gravar = tk.Button(toolbar, text="⏸ Pausar Log", command=self.alternar_gravacao, bg="#3e4451", fg="white", relief="flat", padx=8, pady=2, font=("Sans", 8, "bold"))
        self.btn_gravar.pack(side="left", padx=(0, 5))
        tk.Button(toolbar, text="📂 Pasta", command=self.abrir_pasta, bg="#3e4451", fg="white", relief="flat", padx=8, pady=2, font=("Sans", 8, "bold")).pack(side="left", padx=(0, 5))
        self.lbl_status = tk.Label(toolbar, text="● CSV Ativo", font=("Sans", 8, "bold"), fg="#2ecc71", bg="#282c34")
        self.lbl_status.pack(side="right")

        main = tk.Frame(self.frame_completo, bg="#181a20", padx=12, pady=4)
        main.pack(fill="both", expand=True)
        self.ui_cpu = self.criar_bloco(main, self.cpu_nome[:42], "#e5c07b")
        self.ui_ram = self.criar_bloco(main, self.ram_nome, "#61afef")
        self.ui_gpu = self.criar_bloco(main, self.gpu_nome[:42], "#98c379")
        self.ui_ssd = self.criar_bloco(main, self.ssd_nome[:42], "#c678dd")

        self.frame_gamer = tk.Frame(root, bg="#0d0e12", padx=8, pady=6)
        self.lbl_gamer = tk.Label(self.frame_gamer, text="Carregando...", font=("Monospace", 9, "bold"), fg="#dcdfe4", bg="#0d0e12", justify="left")
        self.lbl_gamer.pack(side="left", padx=(0, 8))

        g_btns = tk.Frame(self.frame_gamer, bg="#0d0e12")
        g_btns.pack(side="right")
        tk.Button(g_btns, text="↺", command=self.zerar_picos, bg="#282c34", fg="#e5c07b", relief="flat", padx=5, pady=2, font=("Sans", 8, "bold")).pack(side="left", padx=2)
        self.btn_gravar_g = tk.Button(g_btns, text="⏸", command=self.alternar_gravacao, bg="#282c34", fg="#2ecc71", relief="flat", padx=5, pady=2, font=("Sans", 8, "bold")).pack(side="left", padx=2)
        tk.Button(g_btns, text="📂", command=self.abrir_pasta, bg="#282c34", fg="#dcdfe4", relief="flat", padx=5, pady=2, font=("Sans", 8, "bold")).pack(side="left", padx=2)
        tk.Button(g_btns, text="⛶", command=self.ativar_modo_completo, bg="#282c34", fg="#61afef", relief="flat", padx=6, pady=2, font=("Sans", 8, "bold")).pack(side="left", padx=(2, 0))

        self.ativar_modo_completo()
        self.root.protocol("WM_DELETE_WINDOW", self.fechar)
        self.atualizar()

    def forcar_topo(self, ativar=True):
        self.root.attributes("-topmost", ativar)
        acao = "add,above" if ativar else "remove,above"
        try:
            subprocess.Popen(["wmctrl", "-r", "Hardware Monitor", "-b", acao], stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def ativar_modo_gamer(self):
        self.modo_gamer = True
        self.frame_completo.pack_forget()
        self.frame_gamer.pack(fill="both", expand=True)
        self.root.resizable(True, True)
        self.root.geometry("560x58+20+20")
        self.root.after(150, lambda: self.forcar_topo(True))

    def ativar_modo_completo(self):
        self.modo_gamer = False
        self.frame_gamer.pack_forget()
        self.forcar_topo(False)
        self.root.geometry("510x440")
        self.root.resizable(True, True)
        self.frame_completo.pack(fill="both", expand=True)

    def criar_bloco(self, parent, titulo, cor_titulo):
        card = tk.Frame(parent, bg="#21252b", padx=10, pady=5, highlightbackground="#2c313c", highlightthickness=1)
        card.pack(fill="x", pady=3)
        top = tk.Frame(card, bg="#21252b")
        top.pack(fill="x")
        tk.Label(top, text=titulo, font=("Sans", 9, "bold"), fg=cor_titulo, bg="#21252b").pack(side="left")
        lbl_max = tk.Label(top, text="Máx: --", font=("Sans", 8, "bold"), fg="#e06c75", bg="#21252b")
        lbl_max.pack(side="right")
        bar = ttk.Progressbar(card, style="Verde.Horizontal.TProgressbar", length=460, mode="determinate", maximum=100)
        bar.pack(fill="x", pady=3)
        lbl_info = tk.Label(card, text="Carregando...", font=("Sans", 8), fg="#dcdfe4", bg="#21252b")
        lbl_info.pack(anchor="w")
        return {"bar": bar, "info": lbl_info, "max": lbl_max}

    def iniciar_novo_csv(self):
        self.arquivo_csv = os.path.expanduser(f"~/Relatorios_PC/desempenho_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
        self.f_csv = open(self.arquivo_csv, "w", newline="")
        self.writer = csv.writer(self.f_csv)
        self.writer.writerow(["Data_Hora", "CPU_Temp_C", "CPU_Uso_%", "RAM_Usada_GB", "SSD_Temp_C", "GPU_Temp_C", "GPU_Uso_%", "VRAM_MiB", "GPU_Watts", "GPU_Clock_MHz", "Mem_Clock_MHz"])

    def estilo_barra(self, pct):
        return "Verde.Horizontal.TProgressbar" if pct < 60 else ("Amarelo.Horizontal.TProgressbar" if pct < 85 else "Vermelho.Horizontal.TProgressbar")

    def zerar_picos(self):
        for k in self.maximos: self.maximos[k] = 0.0

    def alternar_gravacao(self):
        self.gravando = not self.gravando
        self.lbl_status.config(text="● CSV Ativo" if self.gravando else "⏸ Pausado", fg="#2ecc71" if self.gravando else "#f1c40f")
        self.btn_gravar.config(text="⏸ Pausar Log" if self.gravando else "▶ Retomar Log")
        self.btn_gravar_g.config(text="⏸" if self.gravando else "▶", fg="#2ecc71" if self.gravando else "#f1c40f")

    def abrir_pasta(self):
        subprocess.Popen(["xdg-open", os.path.expanduser("~/Relatorios_PC")])

    def atualizar(self):
        tot2, idle2 = ler_cpu_ticks()
        dt, di = tot2 - self.tot1, idle2 - self.idle1
        cpu_u = round(((dt - di) / dt) * 100.0, 1) if dt > 0 else 0.0
        self.tot1, self.idle1 = tot2, idle2
        cpu_t, ssd_t = ler_temp(HWMON_CPU), ler_temp(HWMON_SSD)
        ram_u, ram_t, ram_pct = ler_ram()
        gpu = ler_gpu(self.tipo_gpu)
        for k, v in [("cpu_t", cpu_t), ("cpu_u", cpu_u), ("gpu_t", gpu["temp"]), ("gpu_u", gpu["uso"]), ("watts", gpu["watts"]), ("clock", gpu["clock"]), ("ssd_t", ssd_t)]:
            self.maximos[k] = max(self.maximos[k], v)

        if self.modo_gamer:
            extra_gpu = f" │ {gpu['watts']:.0f}W │ {gpu['clock']}MHz │ VRAM: {gpu['vram_u']}MB" if self.tipo_gpu == "NVIDIA" else ""
            self.lbl_gamer.config(text=f"CPU: {cpu_u:.0f}% ({cpu_t:.0f}°C) │ RAM: {ram_u:.1f}GB │ SSD: {ssd_t:.0f}°C\nGPU: {gpu['uso']:.0f}% ({gpu['temp']:.0f}°C){extra_gpu}")
        else:
            self.ui_cpu["bar"]["value"] = cpu_u
            self.ui_cpu["bar"].configure(style=self.estilo_barra(cpu_u))
            self.ui_cpu["info"].config(text=f"Uso: {cpu_u:.1f}%  |  Temp: {cpu_t:.1f} °C")
            self.ui_cpu["max"].config(text=f"Máx: {self.maximos['cpu_t']:.1f} °C ({self.maximos['cpu_u']:.0f}%)")
            self.ui_ram["bar"]["value"] = ram_pct
            self.ui_ram["bar"].configure(style=self.estilo_barra(ram_pct))
            self.ui_ram["info"].config(text=f"Uso: {ram_u:.2f} / {ram_t:.1f} GiB ({ram_pct:.1f}%)")
            self.ui_ram["max"].config(text=f"Livre: {ram_t - ram_u:.1f} GiB")
            self.ui_gpu["bar"]["value"] = gpu["uso"]
            self.ui_gpu["bar"].configure(style=self.estilo_barra(gpu["uso"]))
            if self.tipo_gpu == "NVIDIA":
                self.ui_gpu["info"].config(text=f"Uso: {gpu['uso']:.0f}% | {gpu['temp']:.0f}°C | VRAM: {gpu['vram_u']}/{gpu['vram_t']}MB | {gpu['watts']:.1f}W | {gpu['clock']}MHz")
                self.ui_gpu["max"].config(text=f"Máx: {self.maximos['gpu_t']:.0f}°C | {self.maximos['watts']:.1f}W | {self.maximos['clock']}MHz")
            else:
                self.ui_gpu["info"].config(text=f"Uso: {gpu['uso']:.0f}% | Temperatura Atual: {gpu['temp']:.1f} °C")
                self.ui_gpu["max"].config(text=f"Máx: {self.maximos['gpu_t']:.1f} °C")
            ssd_pct = min(100.0, (ssd_t / 75.0) * 100.0)
            self.ui_ssd["bar"]["value"] = ssd_pct
            self.ui_ssd["bar"].configure(style=self.estilo_barra(ssd_pct))
            self.ui_ssd["info"].config(text=f"Temp Atual: {ssd_t:.1f} °C  (Limite recomendado: 70 °C)")
            self.ui_ssd["max"].config(text=f"Máx: {self.maximos['ssd_t']:.1f} °C")

        if self.gravando:
            self.writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), cpu_t, cpu_u, ram_u, ssd_t, gpu["temp"], gpu["uso"], gpu["vram_u"], gpu["watts"], gpu["clock"], gpu["mem_clock"]])
            self.f_csv.flush()
        self.root.after(1000, self.atualizar)

    def fechar(self):
        try: self.f_csv.close()
        except Exception: pass
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = MonitorHardwareApp(root)
    root.mainloop()
