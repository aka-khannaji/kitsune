// src/graphql/client.js
//
// One Apollo Client for the app. Two pieces:
//   HttpLink  -> where the GraphQL endpoint is. /graphql is served by the same
//                FastAPI process, so the URL is relative and there is no CORS.
//   ApolloLink-> a small wrapper that adds the login token to every request,
//                the same token the REST calls use.
//
// The cache is the useful part for a beginner: Apollo stores every object it
// receives by type + id, so two screens asking for the same title share one
// copy and one request.
import { ApolloClient, ApolloLink, HttpLink, InMemoryCache } from "@apollo/client";
import { getToken } from "../api/client";

const httpLink = new HttpLink({ uri: "/graphql" });

const authLink = new ApolloLink((operation, forward) => {
  const token = getToken();
  operation.setContext(({ headers = {} }) => ({
    headers: token ? { ...headers, authorization: `Bearer ${token}` } : headers,
  }));
  return forward(operation);
});

export const apolloClient = new ApolloClient({
  link: authLink.concat(httpLink),
  cache: new InMemoryCache(),
});
