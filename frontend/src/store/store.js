// src/store/store.js
//
// The store is the box that holds every slice. There is one slice today
// (library: watchlist + ratings). configureStore also sets up the Redux DevTools
// browser extension and the default middleware for us, which is why there is so
// little code here.
import { configureStore } from "@reduxjs/toolkit";
import libraryReducer from "./librarySlice";

export const store = configureStore({
  reducer: {
    library: libraryReducer,
  },
});
