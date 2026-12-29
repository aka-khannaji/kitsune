// src/hooks/useTitle.js
//
// Same job as before (give the page one `title` object plus loading and error),
// but the data now comes from GraphQL instead of the REST endpoint.
//
// React concept: useQuery runs the query when the hook renders and re-runs it
// when `slug` changes, which is what makes navigating between titles work.
// The page below still speaks snake_case, so `toTitleView` is the single place
// where the GraphQL shape is translated. Keeping that translation here means
// the page component did not have to change at all.
//
// useMemo matters here: the translation builds a new object, and the page has an
// effect that depends on it. Without the memo the page would see a "new" title
// on every render and loop forever.
import { useMemo } from "react";
import { useQuery } from "@apollo/client/react";
import { TITLE_QUERY } from "../graphql/documents";

function toTitleView(data) {
  if (!data || !data.title) return null;
  const t = data.title;
  return {
    id: t.id,
    slug: t.slug,
    title: t.title,
    title_romaji: t.titleRomaji,
    title_native: t.titleNative,
    synopsis: t.synopsis,
    poster: t.poster,
    banner: t.banner,
    accent: t.accent,
    genres: t.genres,
    studios: t.studios,
    score: t.score,
    episodes: t.episodes,
    duration: t.duration,
    status: t.status,
    format: t.format,
    season: t.season,
    year: t.year,
    trailer: t.trailer,
    rating_avg: t.ratingAvg,
    rating_count: t.ratingCount,
    comment_count: t.commentCount,
    my_rating: t.myRating,
    in_watchlist: t.inWatchlist,
    characters: t.characters.map((c) => ({
      name: c.name,
      image: c.image,
      role: c.role,
      voice_actor: c.voiceActor,
    })),
    // The watch block nests two levels deep, so it is translated field by
    // field rather than spread: GraphQL answers camelCase, the tiles read
    // snake_case, and this is the only place that knows both.
    watch: {
      region: t.watch.region,
      attribution: t.watch.attribution,
      updated: t.watch.updated,
      groups: t.watch.groups.map((group) => ({
        key: group.key,
        label: group.label,
        note: group.note,
        offers: group.offers.map((offer) => ({
          provider: offer.provider,
          provider_key: offer.providerKey,
          icon: offer.icon,
          monetization: offer.monetization,
          url: offer.url,
          price: offer.price,
          currency: offer.currency,
        })),
      })),
    },
    comments: t.comments.map((comment) => ({
      id: comment.id,
      body: comment.body,
      created_at: comment.createdAt,
      user: {
        username: comment.user.username,
        display_name: comment.user.displayName,
        accent: comment.user.accent,
      },
    })),
    similar: t.similar,
    collection: t.collection,
  };
}

export function useTitle(slug) {
  const { data, loading, error } = useQuery(TITLE_QUERY, {
    variables: { slug },
    skip: !slug,
  });

  const title = useMemo(() => toTitleView(data), [data]);

  return {
    title,
    loading,
    error: error ? error.message : null,
  };
}
