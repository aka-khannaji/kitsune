// src/graphql/documents.js
//
// Every GraphQL operation the app uses, in one file, so the whole data
// contract is readable in a minute. A `query` reads, a `mutation` writes.
// The $variables are typed: String! means "required String".
import { gql } from "@apollo/client";

// The card fields, reused by the watchlist query below.
const CARD_FIELDS = gql`
  fragment CardFields on TitleCard {
    id
    slug
    title
    poster
    year
    episodes
    genres
    ratingAvg
    ratingCount
  }
`;

// One request for the whole title page: header data, characters, where to
// watch, comments and the "more like this" row. The REST version needed the
// same data from one endpoint that grew with the page.
export const TITLE_QUERY = gql`
  ${CARD_FIELDS}
  query Title($slug: String!) {
    title(slug: $slug) {
      id
      slug
      title
      titleRomaji
      titleNative
      synopsis
      poster
      banner
      accent
      genres
      studios
      score
      episodes
      duration
      status
      format
      season
      year
      trailer {
        id
        site
      }
      ratingAvg
      ratingCount
      commentCount
      myRating
      inWatchlist
      characters {
        name
        image
        role
        voiceActor
      }
      watch {
        region
        attribution
        updated
        groups {
          key
          label
          note
          offers {
            provider
            providerKey
            icon
            monetization
            url
            price
            currency
          }
        }
      }
      comments {
        id
        body
        createdAt
        user {
          username
          displayName
          accent
        }
      }
      similar {
        ...CardFields
      }
      collection {
        key
        title
        count
      }
    }
  }
`;

// The signed-in person's saved titles.
export const WATCHLIST_QUERY = gql`
  ${CARD_FIELDS}
  query Watchlist {
    watchlist {
      ...CardFields
    }
  }
`;

export const SET_WATCHLIST_MUTATION = gql`
  mutation SetWatchlist($titleId: Int!, $action: String!) {
    setWatchlist(titleId: $titleId, action: $action) {
      titleId
      inWatchlist
    }
  }
`;

export const RATE_TITLE_MUTATION = gql`
  mutation RateTitle($titleId: Int!, $score: Int!) {
    rateTitle(titleId: $titleId, score: $score) {
      titleId
      ratingAvg
      ratingCount
      myRating
    }
  }
`;

export const CLEAR_RATING_MUTATION = gql`
  mutation ClearRating($titleId: Int!) {
    clearRating(titleId: $titleId)
  }
`;
