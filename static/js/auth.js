// Compatibility API for clients using the former authentication module.
window.Auth = {
  check: async () => true,
  logout: async () => {},
  isAuthenticated: () => true
};
