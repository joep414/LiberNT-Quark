#!/usr/bin/env python3
# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     VideoPortMapMemory and VideoPortUnmapMemory report failures and honor the process handle
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

HEADER = r'''
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TRUE 1
#define FALSE 0
#define IN
#define OUT
#define OPTIONAL
#define NTAPI
#define VOID void
#define _In_
#define _Out_opt_
#define ASSERT(x) do { if (!(x)) { printf("FAIL assertion %s line %d\n", #x, __LINE__); exit(1); } } while (0)
#define TRACE_(...) ((void)0)
#define INFO_(...) ((void)0)
#define WARN_(...) ((void)0)
#define NT_SUCCESS(s) ((NTSTATUS)(s) >= 0)
#define STATUS_INVALID_PARAMETER ((NTSTATUS)0xC000000D)
#define STATUS_NOT_MAPPED_VIEW ((NTSTATUS)0xC0000019)
#define STATUS_INVALID_HANDLE ((NTSTATUS)0xC0000008)
#define CONTAINING_RECORD(a, t, f) ((t *)((char *)(a) - offsetof(t, f)))
#define MAXUSHORT 0xFFFF
#define RtlZeroMemory(d, n) memset((d), 0, (n))
typedef void *PVOID, *HANDLE;
typedef unsigned char UCHAR, BOOLEAN;
typedef int32_t NTSTATUS;
typedef uint32_t ULONG, *PULONG, UINT, VP_STATUS;
typedef uint64_t ULONGLONG;
typedef uintptr_t ULONG_PTR;
typedef union { struct { ULONG LowPart; int32_t HighPart; } u; int64_t QuadPart; } PHYSICAL_ADDRESS;
typedef struct _LIST_ENTRY { struct _LIST_ENTRY *Flink, *Blink; } LIST_ENTRY, *PLIST_ENTRY;
typedef enum { Internal, PCIBus = 5 } INTERFACE_TYPE;
typedef enum { MmNonCached, MmWriteCombined } MEMORY_CACHING_TYPE;
typedef struct { LIST_ENTRY List; PVOID MappedAddress; ULONG NumberOfUchars; PHYSICAL_ADDRESS IoAddress; ULONG SystemIoBusNumber; UINT MappingCount; } VIDEO_PORT_ADDRESS_MAPPING, *PVIDEO_PORT_ADDRESS_MAPPING;
typedef struct { INTERFACE_TYPE AdapterInterfaceType; ULONG SystemIoBusNumber; PVOID PhysicalDeviceObject; LIST_ENTRY AddressMappingListHead; char MiniPortDeviceExtension[8]; } VIDEO_PORT_DEVICE_EXTENSION, *PVIDEO_PORT_DEVICE_EXTENSION;
#define VIDEO_PORT_GET_DEVICE_EXTENSION(p) CONTAINING_RECORD((p), VIDEO_PORT_DEVICE_EXTENSION, MiniPortDeviceExtension)
#define NtCurrentProcess() ((HANDLE)(intptr_t)-1)
enum { NO_ERROR = 0, ERROR_NOT_ENOUGH_MEMORY = 8, ERROR_INVALID_PARAMETER = 87, PAGE_READWRITE = 4, PAGE_WRITECOMBINE = 0x400, PagedPool = 1, TAG_VIDEO_PORT = 1 };
enum { VIDEO_MEMORY_SPACE_IO = 1, VIDEO_MEMORY_SPACE_USER_MODE = 2, VIDEO_MEMORY_SPACE_DENSE = 4, VIDEO_MEMORY_SPACE_P6CACHE = 8 };

#define PROCESS ((HANDLE)0x44)
#define USER_VIEW ((PVOID)0x700000)
static char Kernel[64];
static HANDLE ViewProcess;
static ULONG ViewProtect;
static int FailUser, FailKernel, FailPool, Unmaps, KernelMaps, Cases, Failures;
static BOOLEAN IsListEmpty(PLIST_ENTRY l) { return l->Flink == l; }
static void InsertHeadList(PLIST_ENTRY l, PLIST_ENTRY e) { e->Flink = l->Flink; e->Blink = l; l->Flink->Blink = e; l->Flink = e; }
static void RemoveEntryList(PLIST_ENTRY e) { e->Blink->Flink = e->Flink; e->Flink->Blink = e->Blink; }
static PVOID ExAllocatePoolWithTag(int t, size_t n, ULONG tag) { return FailPool ? NULL : malloc(n); }
static void ExFreePool(PVOID p) { free(p); }
static BOOLEAN HalTranslateBusAddress(INTERFACE_TYPE t, ULONG b, PHYSICAL_ADDRESS a, PULONG s, PHYSICAL_ADDRESS *o) { *o = a; if (*s) o->QuadPart = 0x3C0; return TRUE; }
static BOOLEAN VpMiniportRangeCovers(PVIDEO_PORT_DEVICE_EXTENSION d, PHYSICAL_ADDRESS a, ULONG n) { return FALSE; }
static PVOID MmMapIoSpace(PHYSICAL_ADDRESS a, size_t n, MEMORY_CACHING_TYPE c) { if (FailKernel) return NULL; KernelMaps++; return Kernel; }
static void MmUnmapIoSpace(PVOID p, size_t n) { ASSERT(p == Kernel && n == 4096); KernelMaps--; }
static NTSTATUS IntVideoPortMapPhysicalMemory(HANDLE Process, PHYSICAL_ADDRESS a, ULONG n, ULONG p, PVOID *va)
{
    if (FailUser) return STATUS_INVALID_PARAMETER;
    ViewProcess = Process;
    ViewProtect = p;
    *va = USER_VIEW;
    return 0;
}
static NTSTATUS ZwUnmapViewOfSection(HANDLE Process, PVOID p)
{
    Unmaps++;
    if (p != USER_VIEW || !ViewProcess) return STATUS_NOT_MAPPED_VIEW;
    if (Process != ViewProcess) return STATUS_INVALID_HANDLE;
    ViewProcess = NULL;
    return 0;
}
static void Expect(const char *Name, int Ok) { Cases++; if (!Ok) { Failures++; printf("FAIL %s\n", Name); } }
'''

MAIN = r'''
static VIDEO_PORT_DEVICE_EXTENSION Device = { PCIBus };
static PVOID View;
static VP_STATUS Map(HANDLE Process, ULONG Space)
{
    PHYSICAL_ADDRESS Address = { .QuadPart = 0xE0000000 };
    ULONG Length = 4096;
    View = Process;
    return VideoPortMapMemory(Device.MiniPortDeviceExtension, Address, &Length, &Space, &View);
}
static VP_STATUS Unmap(PVOID Address, HANDLE Process) { return VideoPortUnmapMemory(Device.MiniPortDeviceExtension, Address, Process); }
int main(void)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    Device.AddressMappingListHead.Flink = Device.AddressMappingListHead.Blink = &Device.AddressMappingListHead;

    Expect("a mapping in a process succeeds", Map(PROCESS, 0) == NO_ERROR && View == USER_VIEW && ViewProcess == PROCESS);
    Expect("its handle releases it", Unmap(View, PROCESS) == NO_ERROR && !ViewProcess);
    Expect("a mapping in the current process succeeds", Map(NULL, VIDEO_MEMORY_SPACE_USER_MODE) == NO_ERROR && ViewProcess == NtCurrentProcess());
    Expect("no handle releases it from the current process", Unmap(View, NULL) == NO_ERROR && !ViewProcess);
    Expect("a view released twice is an invalid parameter", Unmap(USER_VIEW, NULL) == ERROR_INVALID_PARAMETER);
    Expect("a view of another process is an invalid parameter", Map(PROCESS, 0) == NO_ERROR && Unmap(View, (HANDLE)0x48) == ERROR_INVALID_PARAMETER && ViewProcess == PROCESS);
    Unmap(USER_VIEW, PROCESS);

    Expect("a mapping in a process is not write-combined unasked", Map(PROCESS, 0) == NO_ERROR && ViewProtect == PAGE_READWRITE);
    Unmap(USER_VIEW, PROCESS);
    Expect("a mapping in a process can be write-combined", Map(PROCESS, VIDEO_MEMORY_SPACE_P6CACHE) == NO_ERROR && ViewProtect == (PAGE_READWRITE | PAGE_WRITECOMBINE));
    Unmap(USER_VIEW, PROCESS);

    FailUser = 1;
    Expect("a failed mapping in a process is an error", Map(PROCESS, 0) == ERROR_NOT_ENOUGH_MEMORY);
    Expect("and returns no address", View == NULL && !ViewProcess);
    FailUser = 0;

    Unmaps = 0;
    Expect("a kernel mapping succeeds", Map(NULL, 0) == NO_ERROR && View == Kernel && KernelMaps == 1);
    Expect("the same range is mapped once", Map(NULL, 0) == NO_ERROR && View == Kernel && KernelMaps == 1);
    Expect("the first release keeps it", Unmap(Kernel, NULL) == NO_ERROR && KernelMaps == 1);
    Expect("the last release unmaps it", Unmap(Kernel, NULL) == NO_ERROR && KernelMaps == 0 && IsListEmpty(&Device.AddressMappingListHead));
    Expect("a kernel mapping is never released as a view", Unmaps == 0);
    FailKernel = 1;
    Expect("a failed kernel mapping is an error", Map(NULL, 0) == ERROR_NOT_ENOUGH_MEMORY && View == NULL);
    FailKernel = 0;
    FailPool = 1;
    Expect("a kernel mapping that cannot be recorded is an error", Map(NULL, 0) == ERROR_NOT_ENOUGH_MEMORY && View == NULL);
    Expect("and is not leaked", KernelMaps == 0);
    FailPool = 0;

    Unmaps = 0;
    Expect("ports need no mapping", Map(NULL, VIDEO_MEMORY_SPACE_IO) == NO_ERROR && View == (PVOID)0x3C0 && !KernelMaps);
    Expect("releasing ports succeeds and touches no view", Unmap(View, NULL) == NO_ERROR && Unmaps == 0);
    Expect("no address is an invalid parameter", Unmap(NULL, NULL) == ERROR_INVALID_PARAMETER);

    KernelMaps = 0;
    Map(NULL, 0);
    VideoPortFreeDeviceBase(Device.MiniPortDeviceExtension, Kernel);
    Expect("VideoPortFreeDeviceBase releases a kernel mapping", KernelMaps == 0);
    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
resource = (options.root / 'subsystems/win/win32k/drivers/videoprt/resource.c').read_text(encoding='latin-1').replace('\r\n', '\n')
names = ('IntVideoPortMapMemory', 'IntVideoPortUnmapMemory', 'VideoPortFreeDeviceBase', 'VideoPortMapMemory', 'VideoPortUnmapMemory')
parts = [re.search(r'(?ms)^(?:PVOID|VOID|VP_STATUS) NTAPI\n' + name + r'\(.*?^\}\n', resource).group(0) for name in names]
with tempfile.TemporaryDirectory() as temp:
    source, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    source.write_text('\n'.join([HEADER, *parts, MAIN]))
    subprocess.run([options.cc, '-std=gnu11', '-w', '-g', '-fsanitize=address,undefined', '-Werror=implicit-function-declaration', '-o', str(binary), str(source)], check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
