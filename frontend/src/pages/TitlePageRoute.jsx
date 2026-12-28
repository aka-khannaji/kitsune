// src/pages/TitlePageRoute.jsx
//
// The title page is the only screen that uses GraphQL, so it is the only screen
// that needs Apollo. This small wrapper is what App.jsx loads lazily: React
// fetches this file (and with it Apollo) the first time someone opens a title,
// and never on the home page. That keeps Apollo out of the bundle a phone has
// to download before the first paint.
import { ApolloProvider } from "@apollo/client/react";
import { apolloClient } from "../graphql/client";
import { TitlePage } from "./TitlePage";

export function TitlePageRoute(props) {
  return (
    <ApolloProvider client={apolloClient}>
      <TitlePage {...props} />
    </ApolloProvider>
  );
}

export default TitlePageRoute;
