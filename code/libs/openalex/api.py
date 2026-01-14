import os
import json
import hashlib
import numpy as np
import requests

class OpenAlex:
    ORCID_URL_PREFIX = 'https://orcid.org/'
    OA_URL_PREFIX = 'https://openalex.org/'
    OA_API_URI = 'https://api.openalex.org'
    GSCHOLAR_URL_PREFIX = 'https://scholar.google.com/citations?user='
    ROR_URL_PREFIX = 'https://ror.org/'

    OK = 0
    GSCHOLAR_WRONG_URL = 1
    ORCID_WRONG_URL = 2
    ORCID_OK = 3
    GSCHOLAR_OK = 4
    NAMES_OK = 5
    MAX_RESULTS_PER_PAGE = 200

    def __init__(self, id=None, firstname=None, lastname=None, fullname=None, orcid=None, emails_admin=None, cache_dir=None):
        self.id = id
        self.firstname = firstname
        self.lastname = lastname
        self.fullname = fullname
        self.orcid = None if not orcid else orcid.replace(OpenAlex.ORCID_URL_PREFIX, '')
        self.emails_admin = emails_admin
        self.cache_dir = cache_dir

    ############################################################
    # API CALL
    ############################################################

    def get_email_admin(self):
        return np.random.choice(self.emails_admin, 1)[0] if self.emails_admin else None

    @staticmethod
    def get_uri(entity, filter, email, cursor='*'):
        # entity: authors, works, institutions
        url = f"{OpenAlex.OA_API_URI}/{entity}?filter={filter}&per-page={OpenAlex.MAX_RESULTS_PER_PAGE}&cursor={cursor}&mailto={email}"
        return url

    @staticmethod
    def get_cache_fn(api_url, cache_dir):
        entity = api_url.split(f"{OpenAlex.OA_API_URI}/")[-1].split('?')[0]
        filter = api_url.split('filter=')[-1].split('&')[0]
        cursor = api_url.split('cursor=')[-1].split('&')[0]
        page = api_url.split('per-page=')[-1].split('&')[0]

        fn = f"{filter}_{cursor}_{page}".replace('.','_').replace(" ",'_').replace('*','_')
        fn = f"{hashlib.sha512(fn.encode()).hexdigest()}.json"

        path = os.path.join(cache_dir, entity)
        os.makedirs(path, exist_ok=True)

        cache_fn = os.path.join(path, fn)
        return cache_fn

    @staticmethod
    def cache(data, api_url, cache_dir):
        fn = OpenAlex.get_cache_fn(api_url, cache_dir)
        try:
            with open(fn, 'w') as f:
                json.dump(data, f)
        except Exception as ex:
            # print(f"Error (cache): {ex}")
            pass

    @staticmethod
    def load_from_cache(api_url, cache_dir):
        fn = OpenAlex.get_cache_fn(api_url, cache_dir)
        try:
            with open(fn, 'r') as f:
                data = json.load(f)
                return data
        except Exception as ex:
            # print(f"Error (load_from_cache): {ex}")
            pass

        return None

    @staticmethod
    def call_api(api_url, cache_dir, verbose=False):

        data = OpenAlex.load_from_cache(api_url, cache_dir)
        if data:
            if verbose:
                print('=== loaded from cache ===')
            return data

        if verbose:
            print('=== queried API ===')
        try:
            response = requests.get(api_url)
            response.raise_for_status()  # Raise an exception for 4xx and 5xx status codes
            data = response.json()  # Parse the response as JSON
            OpenAlex.cache(data=data, api_url=api_url, cache_dir=cache_dir)
            return data
        except requests.exceptions.RequestException as ex:
            print(f"Error (call_api): {ex}")
            return None

    ############################################################
    # SEARCH
    ############################################################

    def search(self):
        status = self.OK
        results = ''

        if (self.firstname and self.lastname) or self.fullname:
            status = self.NAMES_OK
            results = self._search_by_name()
            return results, status

        if self.orcid:
            if self.orcid.startswith('http') and not self.orcid.startswith(OpenAlex.ORCID_URL_PREFIX):
                status = self.ORCID_WRONG_URL
            else:
                status = self.ORCID_OK
                results = self._search_by_orcid()
            return results, status

        return results, status

    def _search_by_name(self, cursor='*'):

        results = None
        while cursor:
            if self.fullname:
                filter = f"display_name.search:{self.fullname}"
            else:
                filter = f"display_name.search:{self.firstname} {self.lastname}"

            email = self.get_email_admin()
            url = OpenAlex.get_uri(entity='authors', filter=filter, cursor=cursor, email=email)

            tmp = OpenAlex.call_api(url, self.cache_dir)

            cursor = None if not tmp else tmp['meta']['next_cursor']
            if results is None:
                results = tmp
            else:
                results['results'].extend(tmp['results'])

        return results

    def _search_by_orcid(self):
        filter = f"orcid:{self.orcid}"
        email = self.get_email_admin()
        url = OpenAlex.get_uri(entity='authors', filter=filter, email=email)
        results = OpenAlex.call_api(url, self.cache_dir)
        return results

    # @staticmethod
    # def parse_search_results(results):
    #     html = "<h3>Results</h3>"
    #     meta = results['meta']
    #     one = meta['count'] == 1
    #     html = html + f"<p>{meta['count']} author{'' if one else 's'} match{'es' if one else ''} your query.</p>"

    #     html = html + "<table id='table-results'><thead><tr><th>#</th><th>Name</th><th>Hint</th><th>Publications</th><th>Citations</th><th>h-index</th><th>i10-index</th><th>Last known institution</th><th>ORCID</th><th>Download</th><th>Visualize</th></tr></thead><tbody>"
    #     counter = 0
    #     for obj in results['results']:
    #         counter += 1
    #         id = obj['id'].replace(OpenAlex.OA_URL_PREFIX, '')
    #         hints = [obj2['display_name'] for obj2 in obj['x_concepts'] if obj2['score'] > 0]
    #         # hints = np.random.choice(hints, min(3, len(hints)), replace=False)
    #         hints = f"{COMMA_SEPARATOR}".join(hints[:min(3, len(hints))])
    #         citations = obj['cited_by_count']

    #         html = html + "<tr>"
    #         html = html + f"<td>{counter}</td>"
    #         html = html + f"<td>{obj['display_name']}</td>"
    #         html = html + f"<td>{hints}</td>"
    #         html = html + f"<td>{obj['works_count']}</td>"
    #         html = html + f"<td>{citations}</td>"
    #         html = html + f"<td>{obj['summary_stats']['h_index']}</td>"
    #         html = html + f"<td>{obj['summary_stats']['i10_index']}</td>"
    #         html = html + f"<td>{'' if 'last_known_institutions' not in obj or not obj['last_known_institutions'] else f'{COMMA_SEPARATOR}'.join([lki['display_name'] for lki in obj['last_known_institutions']])}</td>"
    #         if obj['orcid']:
    #             html = html + f"<td><a href={obj['orcid']} target='_blank'>{obj['orcid'].replace(OpenAlex.ORCID_URL_PREFIX, '')}</a></td>"
    #         else:
    #             html = html + f"<td></td>"
    #         html = html + f"<td style='text-align: center'><button id='button_d{id}' class='download-network button-network' onclick='download_network(\"{id}\", \"{citations}\")' title='Download' alt='Download'></button></td>" \
    #                       f"<td style='text-align: center'><button id='button_s{id}' class='show-network button-network' onclick='plot_network(\"{id}\", \"{citations}\")' title='Visualize' alt='Visualize'></button></td>"
    #         html = html + "</tr>"
    #     html = html + "</tbody></table>"
    #     return html
