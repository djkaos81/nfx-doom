/* SPDX-License-Identifier: GPL-2.0-or-later
   Starts the builder's window with the Python that lies beside it. */
#define UNICODE
#include <windows.h>
#include <wchar.h>
int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, PWSTR line, int show) {
    static wchar_t d[32768], c[66000]; STARTUPINFOW s = {.cb = sizeof s}; PROCESS_INFORMATION i; DWORD n = GetModuleFileNameW(0, d, 32768); while (n && d[n - 1] != L'\\') n--; d[n] = 0;
    swprintf(c, 66000, L"\"%lsruntime\\pythonw.exe\" \"%lsapp\\builder.py\"", d, d);
    if (!CreateProcessW(0, c, 0, 0, 0, 0, 0, d, &s, &i)) { MessageBoxW(0, L"The builder cannot start. Unpack the whole zip file into a folder first, then start it from there.", L"WAD Cartridge Builder", MB_ICONERROR); return 1; }
    return 0;
}
