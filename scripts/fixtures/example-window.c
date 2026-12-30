// Run only inside the private Xvfb display created by check-qt-examples.py.
#include <X11/Xlib.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static int visible(Display *d, Window w, const char *expected)
{
    XWindowAttributes attr;
    if (!XGetWindowAttributes(d, w, &attr) || attr.map_state != IsViewable
        || attr.width < 10 || attr.height < 10)
        return 0;
    char *title = NULL;
    XFetchName(d, w, &title);
    int match = !*expected || (title && strstr(title, expected));
    if (title)
        XFree(title);
    return match;
}

int main(int argc, char **argv)
{
    Display *d = XOpenDisplay(NULL);
    if (!d || argc != 2)
        return 1;
    Window root = DefaultRootWindow(d);
    for (int attempt = 0; attempt < 600; ++attempt) {
        Window parent, top, *children = NULL, window = None;
        unsigned n = 0;
        XQueryTree(d, root, &top, &parent, &children, &n);
        for (unsigned i = 0; i < n; ++i)
            if (visible(d, children[i], argv[1]))
                window = children[i];
        if (children)
            XFree(children);
        if (!window) {
            usleep(100000);
            continue;
        }
        // Let the first frame and any deferred QML errors reach the event loop.
        usleep(500000);
        XEvent event = {0};
        if (!*argv[1]) {
            // The button example has no title. A real click must run its Bend handler.
            event.xbutton.window = window;
            event.xbutton.root = root;
            event.xbutton.x = event.xbutton.y = 5;
            event.xbutton.button = Button1;
            event.xbutton.same_screen = True;
            event.type = ButtonPress;
            XSendEvent(d, window, False, ButtonPressMask, &event);
            event.type = ButtonRelease;
            event.xbutton.state = Button1Mask;
            XSendEvent(d, window, False, ButtonReleaseMask, &event);
        } else {
            event.xclient.type = ClientMessage;
            event.xclient.window = window;
            event.xclient.message_type = XInternAtom(d, "WM_PROTOCOLS", False);
            event.xclient.format = 32;
            event.xclient.data.l[0] = XInternAtom(d, "WM_DELETE_WINDOW", False);
            XSendEvent(d, window, False, NoEventMask, &event);
        }
        XCloseDisplay(d);
        return 0;
    }
    fprintf(stderr, "No visible example window matching '%s'\n", argv[1]);
    return 1;
}
