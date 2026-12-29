// src/pages/PlayerPageRoute.jsx
//
// Same job as TitlePageRoute: the player reads a title through the GraphQL
// client, so it needs Apollo above it. Wrapping it here means App.jsx can load
// the whole thing lazily and Apollo stays out of the bundle a phone downloads
// before the first paint.
import { ApolloProvider } from "@apollo/client/react";
import { apolloClient } from "../graphql/client";
import { PlayerPage } from "./PlayerPage";

export function PlayerPageRoute(props) {
  return (
    <ApolloProvider client={apolloClient}>
      <PlayerPage {...props} />
    </ApolloProvider>
  );
}

export default PlayerPageRoute;
