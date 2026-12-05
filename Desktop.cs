using System;
using System.Runtime.InteropServices;
using System.Collections.Generic;

public static class Desktop
{
    [StructLayout(LayoutKind.Sequential)]
    public struct Point { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)]
    struct Rect { public int Left, Top, Right, Bottom; }

    [DllImport("user32.dll")] static extern bool SystemParametersInfo(uint action, uint parameter, out Rect rect, uint flags);
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();

    [ComImport, Guid("6d5140c1-7436-11ce-8034-00aa006009fa"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface Services
    {
        [return: MarshalAs(UnmanagedType.IUnknown)]
        object QueryService(ref Guid service, ref Guid iid);
    }
    [ComImport, Guid("000214e2-0000-0000-c000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface Browser
    {
        void _VtblGap1_12();
        [return: MarshalAs(UnmanagedType.IUnknown)]
        object QueryActiveShellView();
    }
    [ComImport, Guid("cde725b0-ccc9-4519-917e-325d72fab4ce"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface View
    {
        void _VtblGap1_3();
        IntPtr Item(int index);
        int ItemCount(uint flags);
        void _VtblGap2_3();
        void GetItemPosition(IntPtr item, out Point position);
        void GetSpacing(out Point spacing);
        void _VtblGap3_3();
        void SelectAndPositionItems(int count,
            [MarshalAs(UnmanagedType.LPArray, SizeParamIndex=0)] IntPtr[] items,
            [MarshalAs(UnmanagedType.LPArray, SizeParamIndex=0)] Point[] positions, uint flags);
    }
    [ComImport, Guid("1af3a467-214f-4298-908e-06b03e0b39f9"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface View2
    {
        void _VtblGap1_26();
        ShellItem GetItem(int index, ref Guid iid);
    }
    [ComImport, Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ShellItem
    {
        void _VtblGap1_2();
        [return: MarshalAs(UnmanagedType.LPWStr)]
        string GetDisplayName(uint format);
    }

    static View GetView(object desktop)
    {
        Guid service = new Guid("4c96be40-915c-11cf-99d3-00aa004ae837");
        Guid iid = typeof(Browser).GUID;
        return (View)((Browser)((Services)desktop).QueryService(ref service, ref iid)).QueryActiveShellView();
    }

    public class Icon { public string id, name; public int x, y; }
    public class Snapshot { public int width, height, dx, dy; public Icon[] icons; }

    public static Snapshot Read(object desktop)
    {
        SetProcessDPIAware();
        var view = GetView(desktop);
        var view2 = (View2)view;
        Guid iid = typeof(ShellItem).GUID;
        Rect area;
        if (!SystemParametersInfo(48, 0, out area, 0)) throw new InvalidOperationException("Work area unavailable.");
        Point spacing;
        view.GetSpacing(out spacing);
        var icons = new List<Icon>();
        int count = view.ItemCount(2);
        for (int i = 0; i < count; i++)
        {
            var item = view2.GetItem(i, ref iid);
            IntPtr pidl = view.Item(i);
            try
            {
                Point p;
                view.GetItemPosition(pidl, out p);
                icons.Add(new Icon { id = item.GetDisplayName(0x80028000), name = item.GetDisplayName(0), x = p.X, y = p.Y });
            }
            finally { Marshal.FreeCoTaskMem(pidl); }
        }
        return new Snapshot { width = area.Right-area.Left, height = area.Bottom-area.Top, dx = spacing.X, dy = spacing.Y, icons = icons.ToArray() };
    }

    public static void Place(object desktop, string[] ids, int[] xs, int[] ys)
    {
        var view = GetView(desktop);
        var view2 = (View2)view;
        Guid iid = typeof(ShellItem).GUID;
        var index = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        int count = view.ItemCount(2);
        for (int i = 0; i < count; i++) index.Add(view2.GetItem(i, ref iid).GetDisplayName(0x80028000), i);
        if (count != ids.Length) throw new InvalidOperationException("Desktop items changed.");
        var items = new IntPtr[ids.Length];
        var points = new Point[ids.Length];
        try
        {
            for (int i = 0; i < ids.Length; i++)
            {
                items[i] = view.Item(index[ids[i]]);
                points[i] = new Point { X = xs[i], Y = ys[i] };
            }
            view.SelectAndPositionItems(items.Length, items, points, 0x80);
        }
        finally { foreach (IntPtr item in items) Marshal.FreeCoTaskMem(item); }
    }
}
