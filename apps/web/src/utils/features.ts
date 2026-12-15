// The testing channel is still being finished. Production builds set
// VITE_FEATURE_TESTING=false: its nav entries, routes and admin screens
// disappear, and the API gate (FEATURE_TESTING_CHANNEL) returns 404 for the
// endpoints too. Default on so local development keeps the channel visible.
export const testingChannelEnabled = import.meta.env.VITE_FEATURE_TESTING !== 'false'
