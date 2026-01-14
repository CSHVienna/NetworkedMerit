import os
import io
import logging
import time
import gzip
import zipfile
from collections.abc import Iterable

import duckdb
import polars as pl
import pyarrow as pa
import pyarrow.compute as pc

logging.basicConfig(
    encoding="utf-8",
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)

NUM_BUCKETS = 100
DEFAULT_MAX_PUBLICATIONS_SEQ = 100
OUTPUT_DIR = 'downloads'

WORKS_SCHEMA = pa.schema(
    {
        "wid": pa.uint64(),
        "wid_group": pa.int64(),
        "doi": pa.string(),
        "title": pa.string(),
        "language": pa.string(),
        "publication_date": pa.date32(),
        "type": pa.string(),
        "type_crossref": pa.string(),
        "primary_location_source_display_name": pa.string(),
        "primary_location_is_published": pa.bool_(),
        "apc_paid_value_usd": pa.string(),
        "open_access_is_oa": pa.bool_(),
        "referenced_works_count": pa.int64(),
        "cited_by_count": pa.int64(),
        "countries_distinct_count": pa.int64(),
        "institutions_distinct_count": pa.int64(),
        "locations_count": pa.int64(),
        "is_retracted": pa.bool_(),
        "is_paratext": pa.bool_(),
        "primary_topic_display_name": pa.string(),
        "primary_topic_field_display_name": pa.string(),
        "primary_topic_subfield_display_name": pa.string(),
        "primary_topic_domain_display_name": pa.string(),
        "sustainable_development_goals_id": pa.list_(pa.int8()),
        "sustainable_development_goals_score": pa.list_(pa.int8()),
        "concepts_display_name": pa.list_(pa.string()),
        "concepts_score": pa.list_(pa.float32()),
        "topics_display_name": pa.list_(pa.string()),
        "topics_score": pa.list_(pa.float32()),
        "keywords_keyword": pa.list_(pa.string()),
        "keywords_score": pa.list_(pa.float32()),
        "authorships_author_position": pa.list_(pa.string()),
        "authorships_is_corresponding": pa.list_(pa.bool_()),
        "authorships_author_id": pa.list_(pa.uint64()),
        "referenced_works": pa.list_(pa.uint64()),
        "wid_ref": pa.uint64(),
        "relationship": pa.string(),
    }
)


def init_db(db_file: str, memory_limit: int = 128, threads: int = 8) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(db_file, read_only=True)
    con.execute(f"PRAGMA memory_limit='{memory_limit}GB'")
    con.execute(f"PRAGMA threads={threads}")
    sql_str = """
        PREPARE query_work AS
            SELECT
                work.*,
                $wid_ref::uint64 AS wid_ref,
                $rel::text AS relationship
            FROM work
            WHERE wid_group=$wid_group AND wid=$wid
            LIMIT 1
    """
    con.execute(sql_str)
    return con


def get_author_work_ids(con: duckdb.DuckDBPyConnection, oaid: int, num_buckets: int = NUM_BUCKETS) -> Iterable:
    ### old (problem with duckdb version): 1.4.3
    # id_list = (
    #     con.table("work_id_by_author_id")
    #     .filter(f"oaid_group={oaid % num_buckets} and oaid={oaid}")
    #     .limit(1)
    #     .project("unnest(wid_list) AS wid")
    #     .arrow()["wid"]
    #     .to_pylist()
    # )
    # return id_list
    id_list = (
        con.table("work_id_by_author_id")
        .filter(f"oaid_group={oaid % num_buckets} and oaid={oaid}")
        .limit(1)
        .project("unnest(wid_list) AS wid")
        .arrow()
        .read_all()['wid']
        .to_pylist()
    )
    return id_list

def get_work(
        con: duckdb.DuckDBPyConnection,
        wid: int,
        num_buckets: int = 100,
        wid_ref: int = 0,
        rel: str = "",
) -> pa.Table:
    wid_group = wid % num_buckets
    sql_str = f"""
        EXECUTE query_work(
            wid_group:={wid_group},
            wid:={wid},
            wid_ref:={wid_ref},
            rel:='{rel}'
        )
    """
    df = con.execute(sql_str).fetch_arrow_table()
    return df


def get_works(con: duckdb.DuckDBPyConnection, id_list: Iterable, num_buckets: int = NUM_BUCKETS) -> pa.Table:
    df_list = []
    for elem in id_list:
        df_list.append(get_work(con, elem, num_buckets))
    if len(df_list):
        work_df = pa.concat_tables(df_list)
    else:
        work_df = pa.Table.from_pylist([], schema=WORKS_SCHEMA)
    return work_df


def get_referenced_works(
        con: duckdb.DuckDBPyConnection, work_df: pa.Table, num_buckets: int = NUM_BUCKETS
) -> pa.Table:
    # ref_work_ids = (
    #     con.from_arrow(work_df)
    #     .project("wid, unnest(referenced_works) AS wid_ref")
    #     .distinct()
    #     .sort("wid")
    #     .arrow()
    #     .to_pylist()
    # )

    ref_work_ids = (
        con.from_arrow(work_df)
        .project("wid, unnest(referenced_works) AS wid_ref")
        .distinct()
        .sort("wid")
        .arrow()
        .read_all()
        .to_pylist()
    )
    
    work_df_list = list()
    cnt = 0
    for elem in ref_work_ids:
        wid = elem["wid"]
        wid_ref = elem["wid_ref"]
        work_df_list.append(
            get_work(con, wid_ref, num_buckets, wid, "cited_by")
        )
        if cnt % 100 == 0:
            work_df_list = [pa.concat_tables(work_df_list)]
        cnt += 1
    if len(work_df_list) == 0:
        return pa.Table.from_pylist([], schema=WORKS_SCHEMA)
    else:
        return pa.concat_tables(work_df_list)


def get_referenced_works_join(
        con: duckdb.DuckDBPyConnection, work_df: pa.Table, num_buckets: int = NUM_BUCKETS
) -> pa.Table:
    ref_work_ids = con.from_arrow(work_df).project(
        "wid, unnest(referenced_works) AS wid_ref"
    )
    # res = (
        # con.table("work")
        # .set_alias("a")
        # .join(ref_work_ids.set_alias("b"), "a.wid = b.wid_ref", "inner")
        # .project("a.*, b.wid AS wid_ref, 'cited by' AS relationship")
        # .arrow()
    # )
    # return res
    rel = (
        con.table("work")
        .set_alias("a")
        .join(ref_work_ids.set_alias("b"), "a.wid = b.wid_ref", "inner")
        .project("a.*, b.wid AS wid_ref, 'cited by' AS relationship")
        .arrow()
        .read_all()
    )
    return rel


def get_rev_referenced_works(con: duckdb.DuckDBPyConnection, work_df: pa.Table,
                             num_buckets: int = NUM_BUCKETS) -> pa.Table:
    rel1 = con.from_arrow(work_df)
    rel2 = con.table("work_citation")
    # rev_ref_work_ids = (
    #     rel1.set_alias("a")
    #     .join(
    #         rel2.set_alias("b"),
    #         "a.wid = b.wid_ref",
    #         "inner",
    #     )
    #     .project("b.wid AS wid, b.wid_ref AS wid_ref")
    #     .distinct()
    #     .sort("wid")
    #     .arrow()
    #     .to_pylist()
    # )

    rev_ref_work_ids = (
        rel1.set_alias("a")
        .join(
            rel2.set_alias("b"),
            "a.wid = b.wid_ref",
            "inner",
        )
        .project("b.wid AS wid, b.wid_ref AS wid_ref")
        .distinct()
        .sort("wid")
        .arrow()
        .read_all()
        .to_pylist()
    )

    work_df_list = list()
    cnt = 0
    for elem in rev_ref_work_ids:
        wid = elem["wid"]
        wid_ref = elem["wid_ref"]
        work_df_list.append(get_work(con, wid, num_buckets, wid_ref, "cites"))
        if cnt % 100 == 0:
            work_df_list = [pa.concat_tables(work_df_list)]
        cnt += 1

    if len(work_df_list) == 0:
        return pa.Table.from_pylist([], schema=WORKS_SCHEMA)
    else:
        return pa.concat_tables(work_df_list)


def get_rev_referenced_works_join(con: duckdb.DuckDBPyConnection, work_df: pa.Table,
                                  num_buckets: int = NUM_BUCKETS) -> pa.Table:
    rel1 = con.from_arrow(work_df.drop_columns("wid_ref"))
    rel2 = con.table("work_citation")
    rev_ref_work_ids = (
        rel1.set_alias("a")
        .join(
            rel2.set_alias("b"),
            "a.wid = b.wid_ref",
            "inner",
        )
        .project("b.wid AS wid, b.wid_ref AS wid_ref")
        .sort("wid")
        .distinct()
    )
    res = (
        con.table("work").set_alias("a")
        .join(rev_ref_work_ids.set_alias("b"), "a.wid = b.wid", "inner")
        .project("a.*, b.wid_ref, 'cites' AS relationship")
        .arrow()
        .read_all() # new
    )
    res = res.select(WORKS_SCHEMA.names)
    return res


def get_author_ids(con: duckdb.DuckDBPyConnection, work_df: pa.Table, relation: str = "") -> pa.Table:
    sql_str = f"""
        unnest(authorships_author_id) AS oaid,
        '{relation}' AS relationship
    """
    oaid_df = (
        con.from_arrow(work_df)
        .project(sql_str)
        .distinct()
        .sort("oaid")
        .arrow()
        .read_all() # new
    )
    return oaid_df

def get_authors(con: duckdb.DuckDBPyConnection, oaid_df: pa.Table, num_buckets: int = NUM_BUCKETS) -> pa.Table:
    rel1 = con.from_arrow(oaid_df).aggregate(
        "oaid, list(relationship) AS relationship"
    )
    rel2 = con.table("author")
    df = (
        rel1.set_alias("a")
        .join(
            rel2.set_alias("b"),
            "a.oaid = b.oaid",
            "inner",
        )
        .project("a.relationship, b.*")
        .arrow()
        .read_all() # new
    )
    return df


def get_author_institutions(con: duckdb.DuckDBPyConnection, author_df: pa.Table) -> pa.Table:
    affiliations_iid = con.from_arrow(author_df).project(
        "unnest(affiliations_institution_id) AS iid"
    )
    last_known_iid = con.from_arrow(author_df).project(
        "last_known_institution_id AS iid"
    )
    all_institutions = con.table("institution")
    df = (
        affiliations_iid.union(last_known_iid)
        .distinct()
        .set_alias("a")
        .join(
            all_institutions.set_alias("b"),
            "a.iid = b.iid",
            "inner",
        )
        .project("b.*")
        .distinct()
        .arrow()
        .read_all() # new
    )
    return df


def format_author_data(con: duckdb.DuckDBPyConnection, data: pa.Table, anon: bool = True) -> pl.DataFrame:
    cols = [
        "display_name",
        "hash(oaid) AS id",
        "array_to_string(relationship, ',') AS relationship",
        "works_count",
        "cited_by_count",
        "h_index",
        "mean_citedness_2yr",
        "i10_index",
        "array_to_string(list_transform(affiliations_institution_id, x -> hash(x)), ', ') AS affiliations",
        "CASE WHEN last_known_institution_id IS NOT NULL THEN hash(last_known_institution_id) END AS last_known_affiliation",
        "last_known_institution_country_code AS last_known_affiliation_country",
        "array_to_string(list_transform(x_concepts_display_name, x -> hash(x)), ',') AS topics",
        "counts_by_year::varchar AS counts_by_year",
        "inferred_race",
        "inferred_ethnicity_firstname",
        "inferred_ethnicity_lastname",
        "inferred_ethnicity_fullname",
        "inferred_gender",
    ]

    if anon == True:
        cols = cols[1:]
    res = con.from_arrow(data).project(",".join(cols)).order("id").pl()
    return res


def format_publication_data(con: duckdb.DuckDBPyConnection, data: pa.Table, oaid: int) -> pl.DataFrame:

    cols = [
        "hash(wid) AS id",
        "language",
        "strftime(publication_date, '%Y') AS publication_date",
        "type",
        "type_crossref",
        "primary_location_source_display_name AS publisher",
        "primary_location_is_published AS is_published",
        "apc_paid_value_usd AS apc_paid_value",
        "open_access_is_oa AS open_access",
        "hash(primary_topic_display_name) AS primary_topic_display_name",
        "hash(primary_topic_field_display_name) AS primary_topic_field_display_name",
        "hash(primary_topic_subfield_display_name) AS primary_topic_subfield_display_name",
        "hash(primary_topic_domain_display_name) AS primary_topic_domain_display_name",
        "length(authorships_author_id) AS num_authors",
        "array_to_string(list_transform(authorships_author_id, x -> hash(x)), ', ') AS authors",
        "hash(list_extract(authorships_author_id, list_position(authorships_is_corresponding, true))) AS corresponding_author_id",
        f"list_extract(authorships_author_position, list_position(authorships_author_id, {oaid})) AS author_position",
        f"coalesce(corresponding_author_id = hash({oaid}), false) AS is_corresponding",
        "referenced_works_count",
        "cited_by_count AS received_citations",
        "countries_distinct_count",
        "institutions_distinct_count",
        "locations_count AS online_locations_count",
        "is_retracted",
        "is_paratext",
        "sustainable_development_goals_id::varchar AS sdgs",
        "sustainable_development_goals_score::varchar AS sdg_score",
        "array_to_string(list_transform(list_where(topics_display_name, list_transform(topics_score, x -> x > 0.5)), x -> hash(x)), ', ') AS topics",
        "array_to_string(list_transform(list_where(keywords_keyword, list_transform(keywords_score, x -> x > 0.5)), x -> hash(x)), ', ') AS keywords",
        "array_to_string(list_transform(list_where(concepts_display_name, list_transform(concepts_score, x -> x > 0.5)), x -> hash(x)), ', ') AS concepts",
    ]

    res = con.from_arrow(data).project(",".join(cols)).order("id").pl()
    return res


def format_citation_data(con: duckdb.DuckDBPyConnection, data: pa.Table) -> pl.DataFrame:

    cols = [
        "hash(wid) AS id",
        "language",
        "strftime(publication_date, '%Y') AS publication_date",
        "type",
        "type_crossref",
        "primary_location_source_display_name AS publisher",
        "primary_location_is_published AS is_published",
        "apc_paid_value_usd AS apc_paid_value",
        "open_access_is_oa AS open_access",
        "hash(primary_topic_display_name) AS primary_topic_display_name",
        "hash(primary_topic_field_display_name) AS primary_topic_field_display_name",
        "hash(primary_topic_subfield_display_name) AS primary_topic_subfield_display_name",
        "hash(primary_topic_domain_display_name) AS primary_topic_domain_display_name",
        "length(authorships_author_id) AS num_authors",
        "referenced_works_count",
        "cited_by_count AS received_citations",
        "countries_distinct_count",
        "institutions_distinct_count",
        "locations_count AS online_locations_count",
        "is_retracted",
        "is_paratext",
        "sustainable_development_goals_id::varchar AS sdgs",
        "sustainable_development_goals_score::varchar AS sdg_score",
        "array_to_string(list_transform(list_where(topics_display_name, list_transform(topics_score, x -> x > 0.5)), x -> hash(x)), ', ') AS topics",
        "array_to_string(list_transform(list_where(keywords_keyword, list_transform(keywords_score, x -> x > 0.5)), x -> hash(x)), ', ') AS keywords",
        "array_to_string(list_transform(list_where(concepts_display_name, list_transform(concepts_score, x -> x > 0.5)), x -> hash(x)), ', ') AS concepts",
        "relationship AS reference_kind",
        "hash(wid_ref) AS reference_id",
    ]
    res = (
        con.from_arrow(data)
        .project(",".join(cols))
        .distinct()
        .order("reference_kind, reference_id")
        .pl()
    )
    return res


def format_institution_data(con: duckdb.DuckDBPyConnection, data: pa.Table) -> pl.DataFrame:

    cols = [
        "hash(iid) AS id",
        "type",
        "works_count",
        "cited_by_count",
        "h_index",
        "mean_citedness_2yr",
        "i10_index",
        "country_code",
        "array_to_string(list_transform(x_concepts_display_name, x -> hash(x)), ',') AS x_concepts",
        "counts_by_year::varchar AS counts_by_year",
    ]

    res = con.from_arrow(data).project(",".join(cols)).order("id").pl()
    return res


def create_files(con: duckdb.DuckDBPyConnection,
                 basename: str,
                 oaid: int,
                 authors: pa.Table,
                 works: pa.Table,
                 citations: pa.Table,
                 author_institutions: pa.Table) -> None:
    # author_csv = format_author_data(con, authors, anon=False).write_csv(
    #     quote_style="non_numeric"
    # )
    author_csv_anon = format_author_data(con, authors, anon=True).write_csv(
        quote_style="non_numeric"
    )
    publication_csv = format_publication_data(con, works, oaid).write_csv(
        quote_style="non_numeric"
    )
    citation_csv = format_citation_data(con, citations).write_csv(
        quote_style="non_numeric"
    )
    author_inst_csv = format_institution_data(
        con, author_institutions
    ).write_csv(quote_style="non_numeric")

    buf = io.BytesIO()
    zf = zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=6)
    zf.writestr("authors.csv", author_csv_anon)
    zf.writestr("publications.csv", publication_csv)
    zf.writestr("citations.csv", citation_csv)
    zf.writestr("institutions.csv", author_inst_csv)
    zf.close()
    with open(basename + ".zip", "wb") as fh:
        fh.write(buf.getbuffer())
        buf.close()
    # with gzip.open(basename + "_authors.csv.gz", "wb") as fh:
    #     fh.write(author_csv.encode())


def create_zip_file(oaid, oaid_hash, db_name, memory, threads, output_dir=OUTPUT_DIR, filename=None,
                    max_publications_seq=DEFAULT_MAX_PUBLICATIONS_SEQ, num_buckets=NUM_BUCKETS):
    logger = logging.getLogger()

    con = init_db(db_name, memory, threads)

    # extract works

    start_time = time.time()
    oaid = int(str(oaid).lower().replace('a', ''))
    logger.info(f"processing id {oaid} - hash {oaid_hash:020}")

    try:
        logger.info("get author work IDs")
        work_id_list = get_author_work_ids(con, oaid, num_buckets)

        logger.info("get author works")
        work_df = get_works(con, work_id_list, num_buckets)
        logger.info(f"{len(work_df)} items")

        mode = "seq" if len(work_id_list) <= max_publications_seq else "join"
        logger.info(f"extraction mode: {mode}")
        
        logger.info("extracting cited works")
        if mode == "seq":
            cited_work_df = get_referenced_works(con, work_df)
        else:
            cited_work_df = get_referenced_works_join(con, work_df)
        logger.info(f"{len(cited_work_df)} items")

        logger.info("extracting cited by works")
        if mode == "seq":
            cited_by_work_df = get_rev_referenced_works(con, work_df)
        else:
            cited_by_work_df = get_rev_referenced_works_join(con, work_df)
        logger.info(f"{len(cited_by_work_df)} items")

        # extract authors

        logger.info("extracting coauthor IDs")
        coauthor_ids = get_author_ids(
            con, work_df, relation="coauthor"
        ).filter(pc.field("oaid") != oaid)
        logger.info(f"{len(coauthor_ids)} items")

        logger.info("extracting cited author IDs")
        cited_author_ids = get_author_ids(
            con, cited_work_df, relation="citation"
        )
        logger.info(f"{len(cited_author_ids)} items")

        logger.info("extracting cited by author IDs")
        cited_by_author_ids = get_author_ids(
            con, cited_by_work_df, relation="citation"
        )
        logger.info(f"{len(cited_by_author_ids)} items")

        all_author_ids = pa.concat_tables(
            [
                pa.Table.from_pydict(
                    {"oaid": [oaid], "relationship": ["ego"]},
                    schema=pa.schema(
                        {"oaid": pa.uint64(), "relationship": pa.string()}
                    ),
                ),
                coauthor_ids,
                cited_author_ids,
                cited_by_author_ids,
            ]
        )

        logger.info("extracting all authors")
        author_df = get_authors(con, all_author_ids)
        logger.info(f"{len(author_df)} items")

        logger.info("extracting all authors institutions")
        author_inst_df = get_author_institutions(con, author_df)
        logger.info(f"{len(author_inst_df)} items")

        logger.info("get citations")
        citation_df = pa.concat_tables(
            [
                cited_work_df,
                cited_by_work_df,
            ]
        )

        # store results
        logger.info("store results")

        fn = filename if filename is not None else f"{oaid_hash:020}"
        fn = os.path.join(output_dir, fn)

        create_files(con,
                     fn,
                     oaid,
                     author_df,
                     work_df,
                     citation_df,
                     author_inst_df)
        end_time = time.time()
        elapsed_time = end_time - start_time
        logger.info(f"ID:{oaid}, runtime: {elapsed_time:.2f}")

    except (duckdb.OutOfMemoryException, duckdb.Error) as exp:
        logger.info(exp)
        con.close()
        con = init_db(db_name, memory, threads)

    con.close()
    logger.info("done")


def get_hash(oaid: int, length: int = 20) -> str:
    '''
    Calculate a hash code for a given OpenAlex Author ID (OAID) using DuckDB.
    '''

    # Making sure the OAID is an int and it does not start with A
    oaid = int(str(oaid).lower().replace('a',''))

    # Calculate the hash code
    try:
        con = duckdb.connect()
        query = f"SELECT hash({oaid}) AS hash_code"
        result = con.execute(query).fetchone()[0]
        hashed_id = str(result).zfill(length)
        con.close()
    except Exception as ex:
        hashed_id = None
        print(f"[ERROR] {ex}")

    return hashed_id