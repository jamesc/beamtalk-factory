const socket = new LiveView.LiveSocket("/live", Phoenix.Socket, {});
socket.connect();
window.liveSocket = socket;
