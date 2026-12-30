# live

Pages that are actors. A page holds its state, a click in the browser arrives at one of its methods, and only the parts that changed go back. In the browser runs the JavaScript client of [Phoenix LiveView](https://github.com/phoenixframework/phoenix_live_view), unchanged.

It is a package of its own that knows nothing of the factory, so that it can move out later.

```beamtalk
typed LivePage subclass: Counting
  state: count :: Integer = 0

  messages -> Dictionary(String, Symbol) => #{"more" => #more:}

  more: _values :: Dictionary(String, String) -> Nil =>
    self.count := self.count + 1
    nil

  shell -> List(String) => #("<p>", "</p><button phx-click=""more"">More</button>")
  parts -> List(String) => #("{self.count}")
```

A program needs a `LiveHost`, which says who gets in and which page an address has, one `LivePlaces`, and a `LiveDoor` for the requests below one path. `example/` has all of it.

## What it takes care of

- **Other web pages:** a connection needs exactly one `Origin`, and it must be one of the host's.
- **Who it is:** the host is asked when a connection begins and every minute after that. After an hour the browser has to connect again.
- **The token** that the page was made with has to come back before there is a page.
- **What may be sent:** only the names in `messages`. The values are Strings that nobody has checked.
- **Limits:** see `LiveLimits`. The server has to know the largest size of a message too, and the program starts the server. So give `HTTPServer` the option `#maxMessageSize => LiveLimits new messageBytes`, as `example/` does. Without it the server reads a message of up to 8 MB before this package can refuse it.
- **Typed text** in `typed` is hidden in crash logs and in the inspector.
- **An error of the host** is a refusal, with no more than the class of the error in the log.
- **The headers of the request:** a connection keeps only those that the host names in `loginHeaders`, to ask it again who it is.
- **An error in this package** closes the connection without a crash report, which would show what was typed last.
- **A server that is stopped:** the open page stays, with the class `phx-error` on its element, and loads itself again once the server answers.
- **The end:** a page ends with its connection, also with one that is killed.

What it can't do for you: escape what you put into a part (`LiveDoor escaped:`), check what a message asks for, and keep other sites from showing your page in a frame, where they could lead a click to it: send `frame-ancestors 'none'` in its `content-security-policy`.

## Checks

`beamtalk test` here, and `just check-live` for the browser, which needs Playwright.
