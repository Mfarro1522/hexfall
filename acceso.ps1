# Pone Hexfall en el menu Inicio, con su icono y su identidad: asi, al anclarlo a la
# barra de tareas, el icono anclado y el que cambia de color son el mismo.
$ErrorActionPreference = 'Stop'
$aqui = $PSScriptRoot
$lnk = Join-Path ([Environment]::GetFolderPath('Programs')) 'Hexfall.lnk'
$shell = New-Object -ComObject WScript.Shell
$icono = Join-Path $aqui 'iconos\hexfall.ico'
if (-not (Test-Path -LiteralPath $icono -PathType Leaf)) { throw "Falta el icono de Hexfall: $icono" }
$s = $shell.CreateShortcut($lnk)
$s.TargetPath = "$aqui\motor\PFiles64\Freefall\brain\python\pythonw.exe"
$s.Arguments = "-I -B `"$aqui\hexfall.py`""
$s.WorkingDirectory = $aqui
$s.IconLocation = "$icono,0"
$s.Description = 'Le dices algo y lo hace en tu PC'
$s.Save()
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
[StructLayout(LayoutKind.Sequential, Pack = 4)] public struct PKEY { public Guid f; public uint p; }
[StructLayout(LayoutKind.Explicit, Size = 24)] public struct PVAR { [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public IntPtr s; }
[ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IPS { void GetCount(out uint c); void GetAt(uint i, out PKEY k); void GetValue(ref PKEY k, out PVAR v); void SetValue(ref PKEY k, ref PVAR v); void Commit(); }
public static class Identidad {
  [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
  static extern void SHChangeNotify(int evento, uint flags, string ruta, IntPtr otro);
  public static void Actualizar(string ruta) { SHChangeNotify(0x2000, 5, ruta, IntPtr.Zero); }
  [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
  static extern void SHGetPropertyStoreFromParsingName(string p, IntPtr b, int f, ref Guid i, [MarshalAs(UnmanagedType.Interface)] out IPS s);
  static PKEY K = new PKEY { f = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), p = 5 };
  static IPS Abrir(string p, int f) { var i = typeof(IPS).GUID; IPS s; SHGetPropertyStoreFromParsingName(p, IntPtr.Zero, f, ref i, out s); return s; }
  public static void Poner(string p, string id) { var s = Abrir(p, 2); var v = new PVAR { vt = 31, s = Marshal.StringToCoTaskMemUni(id) }; s.SetValue(ref K, ref v); s.Commit(); Marshal.ReleaseComObject(s); }
  public static string Ver(string p) { var s = Abrir(p, 0); PVAR v; s.GetValue(ref K, out v); var r = Marshal.PtrToStringUni(v.s); Marshal.ReleaseComObject(s); return r; }
}
'@
[Identidad]::Poner($lnk, 'Hexfall.App')
[Identidad]::Actualizar($icono)
[Identidad]::Actualizar($lnk)

# Una copia anclada conserva su propia ruta del icono. Respetar el destino,
# los argumentos y la posicion del anclaje, incluso si tiene otro nombre.
$barra = Join-Path $env:APPDATA 'Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar'
if (Test-Path -LiteralPath $barra) {
    foreach ($archivo in Get-ChildItem -LiteralPath $barra -Filter '*.lnk' -File -Force) {
        $anclado = $shell.CreateShortcut($archivo.FullName)
        if ($anclado.TargetPath -ne $s.TargetPath -or $anclado.Arguments -ne $s.Arguments) { continue }
        $anclado.IconLocation = "$icono,0"
        $anclado.Save()
        [Identidad]::Poner($archivo.FullName, 'Hexfall.App')
        [Identidad]::Actualizar($archivo.FullName)
    }
}
"Hexfall ya esta en el menu Inicio (identidad: $([Identidad]::Ver($lnk)))"
