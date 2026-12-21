<#
Burn an ISO image with Windows' own IMAPI2 at a chosen write speed (isoburn.exe cannot set one).

Without -Burn it only reports the recorder, the media, its blank state and the supported write
speeds, and writes nothing. With -Burn it writes the image as one closed session at the
nearest speed the drive lists.

  powershell -ExecutionPolicy Bypass -File tools\burn_imapi.ps1 -Drive H: -Iso iso\x.iso
  powershell -ExecutionPolicy Bypass -File tools\burn_imapi.ps1 -Drive H: -Iso iso\x.iso -Speed 8 -Burn

-Speed is in multiples of the medium's 1x (CD 75 sectors/s, DVD 675 sectors/s).
-ExpectedMedia checks the disc type before writing. A CD command can also require an ATIP batch
with -ExpectedMid, for example "ATIP 97:26:66".
Windows' read-back check after the burn is turned off, as DiscImageStudio does. Picture data can be
slow or hard to read back, and a failed check reports the whole burn as failed after the data is
already on the disc. -Verify keeps Windows' default check.

-KeepOpen leaves the disc open after this session, so another can be added later. -Append adds a
session to such a disc; it needs -ExpectStart with the LBA the image was made for (`image --start-lba`,
from the next writable address `info` prints), and refuses if the drive would write anywhere else.

-Overwrite (machine mode only) rewrites a formatted DVD+RW in place from LBA 0. Such a disc never
reports blank again, even after an erase, so the caller must already have confirmed losing its data.


-StreamBytes N (Machine mode only) reads the image from standard input instead of -Iso: exactly N bytes,
generated while writing (`synth-image --stream`). The stream is forward-only; IMAPI may ask for its size by
seeking to the end and back before the first read, which is allowed.

-Reload closes the tray again after the eject (tray-loading drives such as the GH70N), so the
burned disc can be read straight away. Without it, push the tray back in before measuring.

While writing it prints a line every 30 s with an estimate from the write speed. That estimate
is time only: IMAPI2's progress events would have to run inside the burn, and a burn can't be
retried on the same disc, so this stays out of the way of the write.

If Write fails, the script says whether that came before or after the time the data should have
taken, and gives the error code. IMAPI2 often reports only E_FAIL, with no reason.

Closing a CD needs some room beyond FreeSectorsOnMedia: on a 359,847-sector CD-R a 359,800-sector
image was refused at the start of Write ("stream too large"), 359,600 sectors went through.
#>
param(
    [string]$Drive = "H:",
    [string]$Iso,
    [double]$Speed = 0,
    [switch]$Burn,
    [switch]$Verify,
    [switch]$Reload,
    [switch]$KeepOpen,
    [switch]$Append,
    [switch]$Overwrite,
    [long]$ExpectStart = -1,
    [switch]$Machine,
    [string]$CancelFile,
    [string]$IdentityPatch,
    [long]$IdentityOffset = 43008,
    [ValidateSet('cd', 'dvd')][string]$ExpectedMedia,
    [ValidatePattern('^ATIP [0-9]{2}:[0-9]{2}:[0-9]{2}$')][string]$ExpectedMid,
    [long]$StreamBytes = 0
)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)  # disc-probe reads this output as UTF-8; Chinese Windows would send GBK
if ($IdentityPatch -and -not $Machine) { throw "Identity patches require Machine mode" }
if ($Overwrite -and -not $Machine) { throw "Overwrite requires Machine mode" }
if ($StreamBytes -gt 0 -and (-not $Machine -or $IdentityPatch)) { throw "-StreamBytes requires Machine mode and no identity patch" }

. (Join-Path $PSScriptRoot 'drive_lock.ps1')
$driveLease = Open-DiscProbeDriveLock $Drive $(if ($Burn) {'burn'} else {'info'})
try {
Add-Type -ReferencedAssemblies System.dll,System.Core.dll,Microsoft.CSharp.dll -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using STATSTG = System.Runtime.InteropServices.ComTypes.STATSTG;
// A seekable, read-only IStream overlay. IMAPI sees the patched bytes while
// the original ISO stays open with FileAccess.Read and cannot be rewritten.
[ComVisible(true), ClassInterface(ClassInterfaceType.None)]
public sealed class IdentityStream : IStream, IDisposable {
    readonly System.IO.FileStream source;
    readonly byte[][] parts;
    readonly long[] offsets;
    readonly long[] ends;
    public IdentityStream(string image, string patchFile, long patchOffset)
        : this(image, System.IO.File.ReadAllBytes(patchFile), patchOffset) { }
    IdentityStream(string image, byte[] patch, long patchOffset) {
        long size = new System.IO.FileInfo(image).Length;
        string magic = System.Text.Encoding.ASCII.GetString(patch, 0, Math.Min(patch.Length, 8));
        // A raw identity slot at the original offset keeps its length-based dispatch.
        // Generic callers pass offset zero, including when the package is 8192 bytes.
        bool rawIdentity = patch.Length == 8192 && patchOffset == 43008;
        bool general = !rawIdentity && magic == "DPPATCH3";
        if (!general && patchOffset != 43008) throw new ArgumentException("Invalid identity patch extent.");
        if (rawIdentity) {
            parts = new byte[][] { patch }; offsets = new long[] { patchOffset }; ends = new long[] { patchOffset + 8192 };
        } else {
            if ((!general && magic != "DPIDPAT2") || patch.Length < 12)
                throw new ArgumentException("Invalid patch bundle.");
            using (var input = new System.IO.BinaryReader(new System.IO.MemoryStream(patch))) {
                input.BaseStream.Position = 8;
                int count = input.ReadInt32();
                if (count < 0 || count > (patch.Length - 12) / 13 || (!general && count != 4))
                    throw new ArgumentException("Invalid patch segment count.");
                parts = new byte[count][]; offsets = new long[count]; ends = new long[count];
                long end = general ? 0 : 43008;
                for (int i = 0; i < count; i++) {
                    if (patch.Length - input.BaseStream.Position < 12) throw new ArgumentException("Short patch header.");
                    offsets[i] = input.ReadInt64();
                    int length = input.ReadInt32();
                    if (length <= 0 || (!general && length != 8192) || offsets[i] < end ||
                        length > patch.Length - input.BaseStream.Position || offsets[i] > size - length)
                        throw new ArgumentException("Invalid patch segment extent.");
                    end = ends[i] = offsets[i] + length;
                    parts[i] = input.ReadBytes(length);
                }
                if (input.BaseStream.Position != patch.Length) throw new ArgumentException("Trailing patch data.");
            }
        }
        source = Open(image);
        if (ends.Length > 0 && ends[ends.Length-1] > source.Length) {
            source.Dispose(); throw new ArgumentException("Short ISO.");
        }
    }
    IdentityStream(IdentityStream original) {
        source = Open(original.source.Name);
        parts = original.parts; offsets = original.offsets; ends = original.ends;
        source.Position = original.source.Position;
    }
    static System.IO.FileStream Open(string image) {
        return new System.IO.FileStream(image, System.IO.FileMode.Open, System.IO.FileAccess.Read, System.IO.FileShare.Read);
    }
    public void Read(byte[] buffer, int count, IntPtr read) {
        long start = source.Position;
        int n = source.Read(buffer, 0, count);
        long end = start + n;
        if (n > 0) {
            int first = Array.BinarySearch(ends, start);
            first = first < 0 ? ~first : first + 1;
            for (int i = first; i < parts.Length && offsets[i] < end; i++) {
                long lo = Math.Max(start, offsets[i]), hi = Math.Min(end, ends[i]);
                Array.Copy(parts[i], lo - offsets[i], buffer, lo - start, hi - lo);
            }
        }
        if (read != IntPtr.Zero) Marshal.WriteInt32(read, n);
    }
    public void Seek(long move, int origin, IntPtr position) {
        long p = source.Seek(move, (System.IO.SeekOrigin)origin);
        if (position != IntPtr.Zero) Marshal.WriteInt64(position, p);
    }
    public void Stat(out STATSTG stat, int flags) { stat = new STATSTG(); stat.type = 2; stat.cbSize = source.Length; }
    public void CopyTo(IStream target, long count, IntPtr read, IntPtr written) {
        byte[] buffer = new byte[65536]; long total = 0;
        IntPtr got = Marshal.AllocHGlobal(4), put = Marshal.AllocHGlobal(4);
        try {
            while (total < count) {
                Read(buffer, (int)Math.Min(buffer.Length, count - total), got);
                int n = Marshal.ReadInt32(got); if (n == 0) break;
                target.Write(buffer, n, put);
                if (Marshal.ReadInt32(put) != n) throw new System.IO.IOException("Short stream write.");
                total += n;
            }
            if (read != IntPtr.Zero) Marshal.WriteInt64(read, total);
            if (written != IntPtr.Zero) Marshal.WriteInt64(written, total);
        } finally { Marshal.FreeHGlobal(got); Marshal.FreeHGlobal(put); }
    }
    public void Write(byte[] b, int n, IntPtr w) { throw new NotSupportedException(); }
    public void SetSize(long n) { throw new NotSupportedException(); }
    public void Commit(int flags) { }
    public void Revert() { throw new NotSupportedException(); }
    public void LockRegion(long o, long n, int t) { throw new NotSupportedException(); }
    public void UnlockRegion(long o, long n, int t) { throw new NotSupportedException(); }
    public void Clone(out IStream stream) {
        stream = new IdentityStream(this);
    }
    public void Dispose() { source.Dispose(); }
}
// The image arrives on standard input while it is written. Forward-only: before the first read IMAPI may seek
// to the end and back to learn the size (DiscImageStudio saw this); any other move is refused, never faked.
[ComVisible(true), ClassInterface(ClassInterfaceType.None)]
public sealed class InputStream : IStream, IDisposable {
    readonly System.IO.Stream source;
    readonly long length;
    long position;
    bool started;
    public InputStream(System.IO.Stream input, long bytes) {
        if (bytes <= 0 || bytes % 2048 != 0) throw new ArgumentException("Stream length must be whole 2048-byte sectors.");
        source = input; length = bytes;
    }
    public void Read(byte[] buffer, int count, IntPtr read) {
        int total = 0;
        while (total < count && position < length) {
            int n = source.Read(buffer, total, (int)Math.Min(count - total, length - position));
            if (n <= 0) throw new System.IO.EndOfStreamException("The stream ended at byte " + position + " of " + length + ".");
            total += n; position += n;
        }
        started |= total > 0;
        if (read != IntPtr.Zero) Marshal.WriteInt32(read, total);
    }
    public void Seek(long move, int origin, IntPtr where) {
        long target = origin == 0 ? move : origin == 1 ? position + move : origin == 2 ? length + move : -1;
        if (target != position && !(!started && (target == 0 || target == length)))
            throw new COMException("The burn stream is forward-only.", unchecked((int)0x80030001));
        position = target;
        if (where != IntPtr.Zero) Marshal.WriteInt64(where, position);
    }
    public void Stat(out STATSTG stat, int flags) { stat = new STATSTG(); stat.type = 2; stat.cbSize = length; }
    public void CopyTo(IStream target, long count, IntPtr read, IntPtr written) {
        byte[] buffer = new byte[65536]; long total = 0;
        IntPtr got = Marshal.AllocHGlobal(4), put = Marshal.AllocHGlobal(4);
        try {
            while (total < count) {
                Read(buffer, (int)Math.Min(buffer.Length, count - total), got);
                int n = Marshal.ReadInt32(got); if (n == 0) break;
                target.Write(buffer, n, put);
                if (Marshal.ReadInt32(put) != n) throw new System.IO.IOException("Short stream write.");
                total += n;
            }
            if (read != IntPtr.Zero) Marshal.WriteInt64(read, total);
            if (written != IntPtr.Zero) Marshal.WriteInt64(written, total);
        } finally { Marshal.FreeHGlobal(got); Marshal.FreeHGlobal(put); }
    }
    public void Write(byte[] b, int n, IntPtr w) { throw new NotSupportedException(); }
    public void SetSize(long n) { throw new NotSupportedException(); }
    public void Commit(int flags) { }
    public void Revert() { throw new NotSupportedException(); }
    public void LockRegion(long o, long n, int t) { throw new NotSupportedException(); }
    public void UnlockRegion(long o, long n, int t) { throw new NotSupportedException(); }
    public void Clone(out IStream stream) { throw new COMException("The burn stream cannot be cloned.", unchecked((int)0x80004001)); }
    public void Dispose() { source.Dispose(); }
}
public static class IsoStream {
    [DllImport("shlwapi.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void SHCreateStreamOnFileEx(string file, uint mode, uint attrs, bool create, IntPtr template, out IStream stream);
    public static IStream Open(string path) {
        IStream s;
        SHCreateStreamOnFileEx(path, 0x20 /* STGM_READ | STGM_SHARE_DENY_WRITE */, 0, false, IntPtr.Zero, out s);
        return s;
    }
}
// Windows SDK imapi2.idl. It is IUnknown, not the format's IDispatch, so PowerShell can't reach it directly.
[ComImport, Guid("D2FFD834-958B-426D-8470-2A13879C6A91"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IBurnVerification {
    void SetBurnVerificationLevel(int value);   // the setter comes first in the vtable
    int GetBurnVerificationLevel();
}
public static class BurnCheck {
    // 0 none, 1 quick, 2 full. Returns what the format reports afterwards.
    public static int Set(object format, int level) {
        IBurnVerification v = (IBurnVerification)format;
        v.SetBurnVerificationLevel(level);
        return v.GetBurnVerificationLevel();
    }
}
// IDiscRecorder2Ex derives from IUnknown. The third method reads MMC data.
[ComImport, Guid("27354132-7F64-5B0F-8F00-5D77AFBE261E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IRecorderRead {
    [PreserveSig]
    int SendCommandNoData(IntPtr cdb, uint cdbSize, IntPtr sense, uint timeout);
    [PreserveSig]
    int SendCommandSendDataToDevice(IntPtr cdb, uint cdbSize, IntPtr sense, uint timeout,
                                     IntPtr buffer, uint capacity);
    [PreserveSig]
    int SendCommandGetDataFromDevice([In, MarshalAs(UnmanagedType.LPArray, SizeParamIndex = 1)] byte[] cdb,
                                     uint cdbSize, [Out, MarshalAs(UnmanagedType.LPArray, SizeConst = 18)] byte[] sense,
                                     uint timeout, IntPtr buffer, uint capacity, out uint fetched);
}
public static class CdBatch {
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern IntPtr VirtualAlloc(IntPtr address, UIntPtr size, uint allocationType, uint protect);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool VirtualFree(IntPtr address, UIntPtr size, uint freeType);
    public static string FormatAtip(byte[] data, uint fetched) {
        // Same lead-in MSF bytes as discprobe.mmc.parse_atip.
        if (fetched < 15 || data.Length < 15 || data[8] == 0 || data[9] >= 60 || data[10] >= 75) return null;
        return String.Format(System.Globalization.CultureInfo.InvariantCulture,
                             "ATIP {0:00}:{1:00}:{2:00}", data[8], data[9], data[10]);
    }
    public static string Read(object recorder) {
        const uint capacity = 2048;
        IntPtr buffer = VirtualAlloc(IntPtr.Zero, (UIntPtr)capacity, 0x3000, 0x04); // page-aligned read buffer
        if (buffer == IntPtr.Zero) return null;
        try {
            byte[] cdb = { 0x43, 2, 4, 0, 0, 0, 0, 8, 0, 0 }; // READ TOC, ATIP, MSF, 2048 bytes
            uint fetched;
            int status = ((IRecorderRead)recorder).SendCommandGetDataFromDevice(
                cdb, (uint)cdb.Length, new byte[18], 10, buffer, capacity, out fetched);
            if (status != 0 || fetched < 15) return null;
            byte[] data = new byte[15];
            Marshal.Copy(buffer, data, 0, data.Length);
            return FormatAtip(data, fetched);
        } finally { VirtualFree(buffer, UIntPtr.Zero, 0x8000); }
    }
}
// Isolated JSONL mode. No recording or exclusive access is acquired by Inspect.
public static class MachineBurn {
    static readonly Guid Events = new Guid("2735413C-7F64-5B0F-8F00-5D77AFBE261E");
    public delegate void UpdateHandler([MarshalAs(UnmanagedType.IDispatch)] object sender,
                                      [MarshalAs(UnmanagedType.IDispatch)] object progress);
    static void Emit(string value) { Console.WriteLine(value); Console.Out.Flush(); }
    static string Number(double value) { return value.ToString(System.Globalization.CultureInfo.InvariantCulture); }
    static string Quote(string value) { return value == null ? "null" : "\"" + value.Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\r", "").Replace("\n", "") + "\""; }
    public static void Run(string drive, string image, double speed, bool burn, string cancel, bool keepOpen = false, bool append = false, long expectStart = -1, bool overwrite = false) {
        RunWithFactory(drive, image, speed, burn, cancel,
            name => Activator.CreateInstance(Type.GetTypeFromProgID(name)),
            (format, handler) => ComEventsHelper.Combine(format, Events, 0x200, handler),
            (format, handler) => ComEventsHelper.Remove(format, Events, 0x200, handler), keepOpen, append, expectStart, "", 43008, overwrite);
    }
    public static void RunPatched(string drive, string image, double speed, bool burn, string cancel, string patch, long offset,
        bool keepOpen = false, bool append = false, long expectStart = -1, bool overwrite = false, long streamBytes = 0) {
        RunWithFactory(drive, image, speed, burn, cancel,
            name => Activator.CreateInstance(Type.GetTypeFromProgID(name)),
            (format, handler) => ComEventsHelper.Combine(format, Events, 0x200, handler),
            (format, handler) => ComEventsHelper.Remove(format, Events, 0x200, handler), keepOpen, append, expectStart, patch, offset, overwrite, streamBytes);
    }
    public static void RunWithFactory(string drive, string image, double speed, bool burn, string cancel,
        Func<string, object> create, Action<object, UpdateHandler> subscribe, Action<object, UpdateHandler> unsubscribe,
        string patch, long offset) {
        RunWithFactory(drive, image, speed, burn, cancel, create, subscribe, unsubscribe, false, false, -1, patch, offset);
    }
    // Injectable COM creation/event boundary for offline tests. Production uses only Run above.
    public static void RunWithFactory(string drive, string image, double speed, bool burn, string cancel,
        Func<string, object> create, Action<object, UpdateHandler> subscribe, Action<object, UpdateHandler> unsubscribe,
        bool keepOpen = false, bool append = false, long expectStart = -1, string patch = "", long offset = 43008,
        bool overwrite = false, long streamBytes = 0) {
        object masterObject = null, recorderObject = null, formatObject = null;
        IStream stream = null;
        UpdateHandler handler = null;
        bool subscribed = false;
        var clock = System.Diagnostics.Stopwatch.StartNew();
        try {
            masterObject = create("IMAPI2.MsftDiscMaster2");
            dynamic master = masterObject;
            for (int i = 0; i < (int)master.Count; i++) {
                object candidate = create("IMAPI2.MsftDiscRecorder2");
                dynamic r = candidate;
                r.InitializeDiscRecorder(master[i]);
                bool found = false;
                foreach (string volume in r.VolumePathNames)
                    if (String.Equals(volume.TrimEnd('\\'), drive.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase)) found = true;
                if (found) { recorderObject = candidate; break; }
                if (Marshal.IsComObject(candidate)) Marshal.FinalReleaseComObject(candidate);
            }
            if (recorderObject == null) throw new InvalidOperationException("No recorder at requested drive.");
            dynamic recorder = recorderObject;
            formatObject = create("IMAPI2.MsftDiscFormat2Data");
            dynamic fmt = formatObject;
            fmt.Recorder = recorder;
            fmt.ClientName = "discprobe-burn";
            if (!fmt.IsCurrentMediaSupported(recorder)) throw new InvalidOperationException("No writable medium.");
            int physical = (int)fmt.CurrentPhysicalMediaType;
            // Physical type plus CURRENT profile, never recorder-supported profiles.
            int profile = 0;
            foreach (object p in recorder.CurrentProfiles) {
                int v = Convert.ToInt32(p);
                if ((physical == 6 && v == 0x1B) || (physical == 7 && v == 0x1A) ||
                    (physical == 8 && v == 0x2B) || (physical == 9 && v == 0x11) ||
                    (physical == 10 && (v == 0x13 || v == 0x14)) ||
                    (physical == 11 && (v == 0x15 || v == 0x16)) ||
                    (physical == 13 && v == 0x2A)) profile = v;
            }
            if (profile == 0) throw new InvalidOperationException("Inserted medium is not a supported writable DVD.");
            bool rewritable = profile == 0x13 || profile == 0x14 || profile == 0x1A || profile == 0x2A;
            bool blank = ((bool)fmt.MediaPhysicallyBlank || (rewritable && (bool)fmt.MediaHeuristicallyBlank)) && (((int)fmt.CurrentMediaStatus & 2) != 0);
            long free = (long)fmt.FreeSectorsOnMedia;
            bool closed = (((int)fmt.CurrentMediaStatus & (1 << 14)) != 0) || free <= 0;
            long nwa = (long)fmt.NextWritableAddress;
            if (keepOpen && append) throw new InvalidOperationException("Append must close the disc.");
            if (append != (expectStart >= 0)) throw new InvalidOperationException("Append needs ExpectStart.");
            var speeds = new System.Collections.Generic.List<int>();
            foreach (object s in fmt.SupportedWriteSpeeds) {
                int value = Convert.ToInt32(s);
                if (value > 0 && !speeds.Contains(value)) speeds.Add(value);
            }
            speeds.Sort();
            if (!burn) {
                var values = speeds.ConvertAll(s => Number(s / 675.0));
                Emit("{\"media\":\"dvd\",\"blank\":" + (blank ? "true" : "false") +
                     ",\"current_profile\":" + profile +
                     ",\"vendor\":" + Quote((string)recorder.VendorId) + ",\"product\":" + Quote((string)recorder.ProductId) +
                     ",\"firmware\":" + Quote((string)recorder.ProductRevision) +
                     ",\"free_sectors\":" + free + ",\"closed\":" + (closed ? "true" : "false") +
                     ",\"next_writable\":" + nwa + ",\"speeds_x\":[" + String.Join(",", values) + "]}");
                return;
            }
            if (overwrite) {
                // A formatted DVD+RW never reports BLANK again, even after an erase: it is rewritten
                // in place from LBA 0 with ForceOverwrite, after the caller confirmed losing its data.
                // Only OVERWRITE_ONLY (0x1) media qualify; damaged, protected or finalised states do not.
                int status = (int)fmt.CurrentMediaStatus;
                if (append || keepOpen) throw new InvalidOperationException("Overwrite writes one closed image.");
                if ((profile != 0x1A && profile != 0x2A) || (status & 1) == 0 || (status & 0xFC00) != 0)
                    throw new InvalidOperationException("Overwrite needs a formatted, writable DVD+RW.");
                // The old track's free extent is not the payload: the whole formatted area is rewritten.
                free = (long)fmt.TotalSectorsOnMedia;
            } else if (append) {
                if (blank || closed || expectStart <= 0 || nwa != expectStart)
                    throw new InvalidOperationException("Append requires an open recorded DVD and matching NWA.");
            } else if (!blank) throw new InvalidOperationException("Disc is not physically blank; refusing write.");
            if (streamBytes > 0 && (keepOpen || append || !String.IsNullOrEmpty(patch)))
                throw new InvalidOperationException("A streamed image is one closed session without patches.");
            long bytes = streamBytes > 0 ? streamBytes : new System.IO.FileInfo(image).Length;
            if (bytes <= 0 || bytes % 2048 != 0 || bytes / 2048 > free)
                throw new InvalidOperationException("Image size invalid or exceeds free sectors.");
            if (speeds.Count == 0) throw new InvalidOperationException("No supported write speeds.");
            int chosen = speeds[0];
            if (speed > 0) {
                foreach (int s in speeds) if (Math.Abs(s / 675.0 - speed) < Math.Abs(chosen / 675.0 - speed)) chosen = s;
                if (Math.Abs(chosen / 675.0 - speed) > Math.Max(.03, speed * .01))
                    throw new InvalidOperationException("Requested speed unsupported by inserted disc.");
            }
            fmt.BufferUnderrunFreeDisabled = false;
            fmt.ForceMediaToBeClosed = !keepOpen;
            fmt.ForceOverwrite = overwrite;
            if (BurnCheck.Set(formatObject, 0) != 0) throw new InvalidOperationException("Cannot disable verification.");
            fmt.SetWriteSpeed(chosen, false);
            int actualSpeed = (int)fmt.CurrentWriteSpeed;
            if (actualSpeed <= 0) throw new InvalidOperationException("Recorder did not report a valid actual speed.");
            Emit("{\"type\":\"speed\",\"actual_x\":" + Number(actualSpeed / 675.0) + "}");
            handler = delegate(object sender, object data) {
                dynamic update = data;
                if (!String.IsNullOrEmpty(cancel) && System.IO.File.Exists(cancel)) {
                    ((dynamic)sender).CancelWrite();
                    return;
                }
                double count = (double)update.SectorCount;
                double fraction = count > 0 ? ((double)update.LastWrittenLba - (double)update.StartLba + 1) / count : 0;
                // Data completion is not session completion. Keep the bar below 100% until Write returns.
                fraction = Math.Max(0, Math.Min(.999, fraction));
                Emit("{\"type\":\"progress\",\"fraction\":" + Number(fraction) +
                     ",\"elapsed_s\":" + Number((double)update.ElapsedTime) +
                     ",\"eta_s\":" + Number((double)update.RemainingTime) +
                     ",\"stage\":\"imapi-" + (int)update.CurrentAction + "\"}");
            };
            subscribe(formatObject, handler);
            subscribed = true;
            stream = streamBytes > 0 ? (IStream)new InputStream(Console.OpenStandardInput(), streamBytes)
                   : String.IsNullOrEmpty(patch) ? IsoStream.Open(image) : new IdentityStream(image, patch, offset);
            if (!String.IsNullOrEmpty(cancel) && System.IO.File.Exists(cancel))
                throw new OperationCanceledException("Cancelled before Write.");
            fmt.Write(stream); // exactly once; never retry a failed WRITE
            Emit("{\"type\":\"progress\",\"fraction\":1,\"elapsed_s\":" + Number(clock.Elapsed.TotalSeconds) + ",\"eta_s\":0,\"stage\":\"completed\"}");
        } catch (Exception e) {
            Exception detail = e;
            while (detail.InnerException != null) detail = detail.InnerException;
            Console.Error.WriteLine("Burn/inspection failed. Details: 0x" + detail.HResult.ToString("X8") + " " + detail.Message);
            throw;
        } finally {
            if (subscribed) unsubscribe(formatObject, handler);
            if (stream is IDisposable) ((IDisposable)stream).Dispose();
            else if (stream != null && Marshal.IsComObject(stream)) Marshal.FinalReleaseComObject(stream);
            if (formatObject != null && Marshal.IsComObject(formatObject)) Marshal.FinalReleaseComObject(formatObject);
            if (recorderObject != null && Marshal.IsComObject(recorderObject)) Marshal.FinalReleaseComObject(recorderObject);
            if (masterObject != null && Marshal.IsComObject(masterObject)) Marshal.FinalReleaseComObject(masterObject);
        }
    }
}
"@

if ($Machine) {
    if ($Verify -or $Reload) { throw "Machine mode does not accept legacy session options" }
    if ($ExpectedMedia -eq 'cd' -or $ExpectedMid) { throw "Machine mode supports DVD only" }
    try { [MachineBurn]::RunPatched($Drive, $Iso, $Speed, [bool]$Burn, $CancelFile, $IdentityPatch, $IdentityOffset, [bool]$KeepOpen, [bool]$Append, $ExpectStart, [bool]$Overwrite, $StreamBytes) }
    catch { exit 1 }
    exit 0
}

function Get-WrittenTo($Recorder) {
    # Where the drive would write next, asked afresh after the failure; $null when it won't say (tray out, busy).
    try {
        $f = New-Object -ComObject IMAPI2.MsftDiscFormat2Data
        $f.Recorder = $Recorder
        if ($f.IsCurrentMediaSupported($Recorder) -and -not $f.MediaHeuristicallyBlank) { return [long]$f.NextWritableAddress }
    } catch { }
    return $null
}

function Write-BurnFailure($Failure, [double]$Seconds, [double]$EstimateSeconds, [string]$DriveName,
                           $Recorder = $null, [long]$StartLba = 0, [long]$ImageSectors = 0) {
    # The picture may be on the disc already, so the bare COM error says too little and sounds too final.
    # The drive's next writable address says how far it got; time alone misled once (a drive at half speed).
    $minutes = "{0:0.0} min" -f ($Seconds / 60)
    $next = if ($Recorder -and $ImageSectors -gt 0) { Get-WrittenTo $Recorder } else { $null }
    if ($null -ne $next -and $next -gt $StartLba) {
        $written = $next - $StartLba
        if ($written -lt 0.99 * $ImageSectors) {
            "The burn failed after $minutes. The drive stopped at LBA ${next}: it wrote {0} of {1} sectors ({2:0} %)." -f $written, $ImageSectors, (100 * $written / $ImageSectors)
        } else {
            "The burn reported an error after $minutes, but the drive says the data is all on the disc (next writable LBA $next): closing it failed."
        }
    } elseif ($EstimateSeconds -gt 0 -and $Seconds -ge 0.95 * $EstimateSeconds) {
        "The burn reported an error after $minutes, around or past the time the data should have taken."
        "So the data has probably reached the disc and closing it failed. That is a guess from the time; the drive did not say how far it got."
    } elseif ($EstimateSeconds -gt 0) {
        "The burn failed partway, after $minutes of about {0:0.0} min: the disc holds only part of the image." -f ($EstimateSeconds / 60)
    } else {
        "The burn failed after $minutes."
    }
    "Error code 0x{0:X8}: {1}" -f $Failure.Exception.HResult, $Failure.Exception.Message
    "To see what the disc holds: python -m discprobe info --drive $DriveName"
}

function Start-WriteHeartbeat([double]$EstimateSeconds, [int]$EverySeconds = 30) {
    # Write() blocks this thread, so another runspace does the talking. It touches no IMAPI2 object.
    $beat = [powershell]::Create()
    [void]$beat.AddScript({
        param($estimate, $every)
        $clock = { param($s) $t = [int][math]::Floor($s); "{0}:{1:00}" -f [math]::Floor($t / 60), ($t % 60) }
        $t0 = Get-Date
        while ($true) {
            Start-Sleep -Seconds $every
            $done = ((Get-Date) - $t0).TotalSeconds
            $left = $estimate - $done
            $state = if ($estimate -le 0) { "no estimate" }
                     elseif ($left -gt 0) { "about $(& $clock $left) left" }
                     else { "past the estimate, closing the disc can take a while" }
            [Console]::WriteLine("  still writing: $(& $clock $done) so far, $state")
        }
    }).AddArgument($EstimateSeconds).AddArgument($EverySeconds)
    [void]$beat.BeginInvoke()
    $beat
}

function Get-CdBatch($Recorder) {
    try {
        # IMAPI permits raw MMC reads for a standard user holding exclusive recorder access.
        [void]$Recorder.AcquireExclusiveAccess($false, 'discprobe')
        try { $batch = [CdBatch]::Read($Recorder) }
        finally { [void]$Recorder.ReleaseExclusiveAccess() }
        return $batch
    } catch { return $null }
}

$master = New-Object -ComObject IMAPI2.MsftDiscMaster2
$recorder = $null
foreach ($id in $master) {
    $r = New-Object -ComObject IMAPI2.MsftDiscRecorder2
    $r.InitializeDiscRecorder($id)
    if ($r.VolumePathNames -contains ($Drive.TrimEnd('\') + '\')) { $recorder = $r }
}
if (-not $recorder) { throw "no IMAPI2 recorder at $Drive" }
"Recorder: $($recorder.VendorId.Trim()) $($recorder.ProductId.Trim()) rev $($recorder.ProductRevision) at $Drive"

$fmt = New-Object -ComObject IMAPI2.MsftDiscFormat2Data
if (-not $fmt.IsRecorderSupported($recorder)) { throw "recorder not supported for data writing" }
$fmt.Recorder = $recorder
$fmt.ClientName = "discprobe"
if (-not $fmt.IsCurrentMediaSupported($recorder)) { throw "no writable medium in $Drive" }

# IMAPI_MEDIA_PHYSICAL_TYPE: 2 CD-R, 3 CD-RW, 8 DVD+R DL, 9 DVD-R, ...
$type = $fmt.CurrentPhysicalMediaType
$isCd = $type -in 1, 2, 3
$media = if ($isCd) { 'CD' } elseif ($type -in 4, 5, 6, 7, 8, 9, 10, 11, 13) { 'DVD' } else { 'unknown' }
if ($Burn -and $ExpectedMedia -and $media -ne $ExpectedMedia) {
    $kind = switch ($type) {
        2 { 'CD-R' } 3 { 'CD-RW' } 6 { 'DVD+R' } 7 { 'DVD+RW' }
        8 { 'DVD+R DL' } 9 { 'DVD-R' } 10 { 'DVD-RW' } 11 { 'DVD-R DL' }
        13 { 'DVD+RW DL' } 18 { 'BD-R' } 19 { 'BD-RE' } default { "$media (IMAPI type $type)" }
    }
    throw "Wrong disc kind: the drive holds $kind. Insert a blank $($ExpectedMedia.ToUpperInvariant()) for this image."
}
$unit = if ($isCd) { 75 } else { 675 }
"Media type $type ($media), blank: $($fmt.MediaHeuristicallyBlank), " +
    "free sectors: $($fmt.FreeSectorsOnMedia), total: $($fmt.TotalSectorsOnMedia), next writable LBA: $($fmt.NextWritableAddress)"
$speeds = @($fmt.SupportedWriteSpeedDescriptors | ForEach-Object {
    "{0:0.#}x ({1} sectors/s, {2})" -f ($_.WriteSpeed / $unit), $_.WriteSpeed, $(if ($_.RotationTypeIsPureCAV) {'CAV'} else {'CLV/ZCLV'})
})
"Supported write speeds: " + ($speeds -join "; ")

if (-not $Iso) { return }
$path = (Resolve-Path $Iso).Path
$sectors = (Get-Item $path).Length / 2048
"Image: $path, $sectors sectors"
if ($sectors -gt $fmt.FreeSectorsOnMedia) { throw "image is larger than the free space on the medium" }
if ($Append) {
    # The image's bytes depend on where they land, so the start has to be exactly the one it was made for.
    if ($ExpectStart -lt 0) { throw "-Append needs -ExpectStart, the LBA the image was made for" }
    if ($fmt.MediaHeuristicallyBlank) { throw "the medium is blank; there is nothing to append to" }
    if ($fmt.NextWritableAddress -ne $ExpectStart) {
        throw "the drive would write at LBA $($fmt.NextWritableAddress), not at $ExpectStart; make the image for that LBA"
    }
} elseif (-not $fmt.MediaHeuristicallyBlank) { throw "medium is not blank; refusing to write (-Append adds a session)" }
if (-not $Burn) { "Dry run: nothing written (add -Burn to write)."; return }
if ($ExpectedMid) {
    $actualMid = if ($isCd) { Get-CdBatch $recorder }
    # The disc kind was checked above from IMAPI's own media type. Reading the ATIP batch needs a raw
    # MMC command that not every drive or account allows; a batch that cannot be read only warns, so
    # CD burns that worked before keep working. A batch that is read and differs still refuses.
    if (-not $actualMid) { Write-Warning "Could not read the CD batch; make sure this blank is from $ExpectedMid." }
    elseif ($actualMid -ne $ExpectedMid) { throw "Wrong CD batch: the drive holds $actualMid. Insert a blank CD from $ExpectedMid." }
}

if ($Speed -gt 0) {
    # Ask for the nearest speed the drive lists: its 8x can be 5410 sectors/s on DVD, and asking
    # for 5400 falls to the 4x below.
    $want = $Speed * $unit
    $nearest = $fmt.SupportedWriteSpeedDescriptors | Sort-Object { [math]::Abs($_.WriteSpeed - $want) } | Select-Object -First 1
    $fmt.SetWriteSpeed($(if ($nearest) { $nearest.WriteSpeed } else { [int]$want }), $false)
}
"Requested write speed: $(if ($Speed -gt 0) {"${Speed}x"} else {'drive default'}); " +
    "drive reports {0:0.#}x" -f ($fmt.CurrentWriteSpeed / $unit)
$fmt.ForceMediaToBeClosed = -not $KeepOpen
if ($KeepOpen) { "The disc stays open for another session." }
if (-not $Verify) {
    $level = [BurnCheck]::Set($fmt, 0)
    if ($level -ne 0) { throw "Windows did not accept turning off its check after the burn (level $level); nothing was written" }
    "Windows' check after the burn: off (-Verify turns it on)"
}
$stream = [IsoStream]::Open($path)
$t0 = Get-Date
"Writing ... (started $($t0.ToString('HH:mm:ss')))"
$estimate = if ($fmt.CurrentWriteSpeed -gt 0) { $sectors / $fmt.CurrentWriteSpeed } else { 0 }
if ($estimate -gt 0) { "The drive does not report progress here. Estimate from the write speed: about {0:0} min." -f ($estimate / 60) }
$beat = Start-WriteHeartbeat $estimate
try {
    try { $fmt.Write($stream) } finally { $beat.Stop(); $beat.Dispose() }
} catch {
    Write-BurnFailure $_ ((Get-Date) - $t0).TotalSeconds $estimate $Drive $recorder $(if ($Append) { $ExpectStart } else { 0 }) $sectors
    exit 1
}
"Done in {0:0.0} min" -f ((Get-Date) - $t0).TotalMinutes
$recorder.EjectMedia()
$closed = $false
if ($Reload) {
    Start-Sleep -Seconds 2
    # Slot and slim drives can't pull the tray in. The burn is already done, so this must not fail the script.
    try { $recorder.CloseTray(); $closed = $true } catch { }
}
if ($closed) { "Tray closed again. Give the drive a few seconds to read the disc." }
else { "The drive ejected the disc. Push the tray back in and wait a few seconds before measuring it." }
} finally {
    if ($null -ne $driveLease) { Close-DiscProbeDriveLock $driveLease }
}
