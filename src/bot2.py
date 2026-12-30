'''
Copyright (C) 2026 Rimantas Rimkevičius

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see https://www.gnu.org/licenses/
'''

# protingas botas!
from objects import City, Troop
from threading import Thread
import client
from time import sleep
from random import random
from all_cities import cities, borders
from common import DIAGONAL, colors, MISSILE_PRICE, MISSILE_RADIUS, SPLASH_RADIUS, nuclear_cities, default_bot_strength
from collections import deque

# zaidimo informacija
actions_happening = []
human_player_cols = []
strength_probability = default_bot_strength # numatytoji reiksme
troops = {}

# boto informacija
my_color = ''
my_gold = 0




# priima serverio zinutes ir koreguoja objektus
def receiver() -> None:
    """Priima serverio žinutes ir atnaujina išmaniojo boto būseną.

    Returns:
        Nieko negrąžina.
    """
    global troops, cities, my_color, my_gold, human_player_cols

    while 1:
        try:
            # priima
            message = client.recv()

            # atskiriu zinutes pobudi ir koreguoju objektus
            if message.startswith('KARYS='):
                id, start_loc, targ_loc, x, y = message[6:].split(';')
                id, x, y = int(id), float(x), float(y)

                # koreguoju reikiama troopa. Jeigu nerandu, sukuriu nauja
                if id in troops:
                    troops[id].x = x
                    troops[id].y = y
                else:
                    # sukuriu nauja troopa
                    if targ_loc in cities:
                        new_troop = Troop(id, cities[start_loc], cities[targ_loc])
                    else:
                        new_troop = Troop(id, cities[start_loc], City())
                    new_troop.x = x
                    new_troop.y = y
                    troops[id] = new_troop


            elif message.startswith('DINGO KARYS='):
                troops.pop(int(message[12:]))


            elif message.startswith('MIESTAS='):
                loc, owner, inhab = message[8:].split(';')
                inhab = int(inhab)

                # koreguoju
                cities[loc].owner = owner
                cities[loc].inhabitants = inhab

            elif message.startswith('PRIDETI AUKSO='): # aukso pridejimas
                col, addition = message[14:].split(';')
                if col == my_color:
                    my_gold += int(addition)


            elif message.startswith('PATOBULINTAS MIESTAS='):
                cities[message[21:]].armoured = True


            elif message.startswith('LAIMEJO='):
                client.game_status = 'PABAIGA'


            elif message.startswith('SPALVA='):
                # pridedu nauja is serverio info
                my_color = message[7:]
                client.game_status = 'ZAIDIMAS'
                # nusiunciu serveriui info, jog tokios spalvos yra botas
                client.send(f'BOTAS={my_color}')

            elif message.startswith('NICKAS='):
                # seku, kada nebelieka zmoniu valdomu zaideju
                p_col = message[7:].split(';')[0]
                human_player_cols.append(p_col)

            elif message == 'ZMOGUS UZDARE LANGA':
                # tikrinu, ar tik botai beliko zaidime. Jeigu taip - botas iseina
                distinct_colors = {col: [c.owner for c in cities.values()].count(col) for col in colors}
                if max( [distinct_colors[p_col] for p_col in human_player_cols] ) == 0:
                    client.game_status = 'no humans left'


        except:
            pass



# neleidzia per greitai atlikti veiksmu. Automatiskai istrina pasibaigusius
def cooldown() -> None:
    """Kas sekundę mažina ir šalina boto vykdomų veiksmų laukimo laikus.

    Returns:
        Nieko negrąžina.
    """
    global actions_happening

    while True:
        sleep(1)

        # sumazina viena sekunde ramybes laikus
        for i in range(len(actions_happening)):
            actions_happening[i][1] -= 1

        # salina pasibaigusios ramybes veiksmus
        for direction, secs_left, action in actions_happening:
            if secs_left <= 0:
                actions_happening.remove([direction, secs_left, action])



# tikrina, ar norimas veiksmas dar nera vykdomas / nepasibaiges ramybes laikas
# loc - norimo veiksmo vieta
# wanted_action - norimas veiksmas
# dir - from, jei norima atlikti veiksma is vietos; to, jei norima atlikti veiksma i vieta
def is_available(loc: str, wanted_action: str, dir: str) -> bool:
    """Tikrina, ar vietoje nėra vykdomo nurodyto veiksmo.

    Args:
        loc: Miesto lokacija.
        wanted_action: Veiksmo pavadinimas.
        dir: Krypties tipas ``"from"`` arba ``"to"``.

    Returns:
        ``True``, jei veiksmas galima atlikti.
    """
    for from_loc, to_loc in [direction.split('->') for direction, _, action in actions_happening if action == wanted_action]:
        if (dir == 'from' and loc == from_loc) or (dir == 'to' and loc == to_loc):
            return False
    return True


# tikrina, ar turi raketu paleidimo aikstele
def nuclear_launch_site_in_possession() -> bool:
    """Tikrina, ar botas valdo bent vieną raketų paleidimo aikštelę.

    Returns:
        ``True``, jei boto miestas turi raketinę aikštelę.
    """
    for key in nuclear_cities:
        if cities[key].owner == my_color:
            return True
    return False



# Dijkstra algoritmas rasti trumpiausia kelia tarp dvieju miestu. Grazina sarasa su miestu lokacijomis, kuriu tvarka yra kelias nuo start_loc iki target_loc.
# start_loc - pradzios miestas
# target_loc - tikslo miestas
# graph - visas miestu grafas (jame nera nurodyta miestu gretimumo struktura)
def dijkstra(start_loc: str, target_loc: str, graph: dict[str, City]) -> list[str]:
    """Suranda trumpiausią miestų kelią Dijkstra algoritmu.

    Args:
        start_loc: Pradinio miesto lokacija.
        target_loc: Tikslo miesto lokacija.
        graph: Miestų objektų žemėlapis.

    Returns:
        Lokacijų sąrašas nuo pradinio iki tikslo miesto.
    """

    # jeigu miestu nera grafe
    if start_loc not in graph or target_loc not in graph:
        return []
    # jeigu jau esu reikiamame mieste
    elif start_loc == target_loc:
        return [target_loc]

    # algoritmas
    d = {loc: float('inf') for loc in graph}
    d[start_loc] = 0
    prec: dict[str, str] = {}
    prec[start_loc] = start_loc

    cannot_reach = False
    while d:
        current_loc = min(d, key=lambda x: d[x])
        current_distance = d[current_loc]

        if current_loc == target_loc:
            break
        elif current_distance == float('inf'):
            cannot_reach = True
            break

        for neighbor in borders[current_loc].split(','):
            if neighbor in d and neighbor in graph:
                distance = current_distance + graph[current_loc].dist_to(graph[neighbor].x, graph[neighbor].y)
                if distance < d[neighbor]:
                    d[neighbor] = distance
                    prec[neighbor] = current_loc

        del d[current_loc]


    # jei nebuvo rastas kelias (grafas nejungus)
    if cannot_reach or target_loc not in prec:
        return []
    
    # surandu kelia pagal prec masyva
    path: deque[str] = deque()
    curr_loc = target_loc
    while curr_loc != prec[curr_loc]:
        path.appendleft(curr_loc)
        curr_loc = prec[curr_loc]
    path.appendleft(curr_loc)
    return list(path)


def bfs(start_loc: str, target_loc: str, graph: dict[str, City]) -> list[str]:
    """Suranda trumpiausią miestų kelią BFS algoritmu.

    Args:
        start_loc: Pradinio miesto lokacija.
        target_loc: Tikslo miesto lokacija.
        graph: Miestų objektai.

    Returns:
        Lokacijų sąrašas nuo pradinio iki tikslo miesto.
    """

    # jeigu miestu nera grafe
    if start_loc not in graph or target_loc not in graph:
        return []
    # jeigu jau esu reikiamame mieste
    elif start_loc == target_loc:
        return [target_loc]

    queue: deque[str] = deque()
    queue.append(start_loc)
    visited: set[str] = set()
    visited.add(start_loc)
    prec: dict[str, str] = {}
    prec[start_loc] = start_loc

    target_found = False
    while queue and not target_found:
        l = queue.popleft()
        for n in borders[l].split(','):
            if n not in visited and n in graph:
                queue.append(n) # bus salinama veliau
                visited.add(n) # niekada nebus pasalinta
                prec[n] = l

                if n == target_loc:
                    target_found = True
                    break

    # jei nebuvo rastas kelias (grafas nejungus)
    if not target_found:
        return []

    # surandu kelia pagal prec masyva
    path: deque[str] = deque()
    curr_loc = target_loc
    while curr_loc != prec[curr_loc]:
        path.appendleft(curr_loc)
        curr_loc = prec[curr_loc]
    path.appendleft(curr_loc)
    return list(path)
    


# suskaiciuoja atstumus tarp nurodytu miestu. Grazina sarasa su atstumais tarp miestu.
# path_locs - sarasas su miestu lokacijomis, tarp kuriu reikia suskaiciuoti atstumus
def location_list_to_total_distance(path_locs: list[str], real_distance: bool = True) -> float:
    """Paverčia miesto lokacijų kelio sąrašą atstumų sąrašu.

    Args:
        path_locs: Miestų lokacijų seka kelyje.
        real_distance: Ar naudoti tikrą atstumą ar laikyti atstumus tarp visų miestų lygius 1.

    Returns:
        Bendras atstumas tarp gretimų miestų.
    """
    if (not real_distance):
        return len(path_locs) - 1
    
    dists = []
    for i in range(len(path_locs)-1):
        dists.append(cities[path_locs[i]].dist_to(cities[path_locs[i+1]].x, cities[path_locs[i+1]].y))
    return sum(dists)


# randa viena (pirmaji) is grafo centriniu mazgu
# graph - visas miestu grafas (jame nera nurodyta miestu gretimumo struktura)
def find_graph_center(graph: dict[str, City]) -> str:
    """Suranda vieną pirmąjį grafo centrinį mazgą.

    Args:
        graph: Miestų objektų žemėlapis.

    Returns:
        Centriniam mazgui priklausanti lokacija arba ``"none"``.
    """
    if (not graph): # jeigu grafas tuscias
        return 'none'
    graph_eccentricities = {loc: vertex_eccentricity(loc, graph) for loc in graph}
    graph_radius = min(graph_eccentricities.values())
    graph_centers = [loc for loc, ecc in graph_eccentricities.items() if ecc == graph_radius]
    return graph_centers[0]


# randa vieno mazgo ekscentriciteta grafe
# loc - mazgo lokacija
# graph - visas miestu grafas (jame nera nurodyta miestu gretimumo struktura)
def vertex_eccentricity(loc: str, graph: dict[str, City]) -> float:
    """Apskaičiuoja vieno miesto ekscentricitetą grafuose.

    Args:
        loc: Miesto lokacija.
        graph: Miestų objektų žemėlapis.

    Returns:
        Didžiausias atstumas nuo nurodyto miesto iki grafo mazgo.
    """
    
    distances_to_vertices = (len(bfs(loc, v, graph)) - 1 for v in graph)
    return max(distances_to_vertices)


# nuolatos stumia visus karius link priesininko teritoriju centro arba raketu paleidimo aiksteles
def push_to_front() -> None:
    """Nuolat stumia boto karių grupes link raketų aikštelės ar priešo centro.

    Returns:
        Nieko negrąžina.
    """
    global actions_happening

    while 1:
        push = False
        target_loc = None
        my_cities = {loc: city for loc, city in cities.items() if city.owner == my_color}

        sleep(5+random())

        # jei botas neturi nei vienos raketu paleidimo aiksteles
        if not nuclear_launch_site_in_possession():
            # randu artimiausia aikstele ir pasiimu
            
            # mano teritoriju grafo centras
            my_center = find_graph_center(my_cities)
            if (my_center == 'none'):
                continue

            # artimiausia aikstele
            nucl_city_objs = (cities[loc] for loc in nuclear_cities)
            closest_nucl_site = min(nucl_city_objs, key=lambda x:bfs(my_center, x.location, cities))
            target_loc = closest_nucl_site.location
            push = True
        else:
            # surandu pranasiausio priesininko teritoriju geografini centra

            # surandu visu priesininku visas teritorijas
            enemies_by_color = {}
            for enemy_col in (c for c in colors if c != my_color):
                enemy_cities = {loc: city for loc, city in cities.items() if city.owner == enemy_col}
                enemies_by_color[enemy_col] = enemy_cities
            # atrenku daugiausia teritoriju turincio zaidejo teritorijas
            enemy_cities = max(enemies_by_color.values(), key=lambda x:len(x.values()))

            # prieso teritoriju grafo centras
            enemy_center = find_graph_center(enemy_cities)
            if (enemy_center == 'none'):
                continue

            target_loc = enemy_center
            push = True


        # stumiu visus karius link ten
        if push:
            for loc, city in my_cities.items():
                try:
                    # randu artimiausia miesta pagal Dijkstra algoritma
                    path = dijkstra(loc, target_loc, cities)

                    if len(path) < 2:
                        continue
                    
                    next_city_loc = path[1]

                    if cities[next_city_loc].owner == my_color and is_available(loc, 'kariu siuntimas', 'from') and is_available(next_city_loc, 'kariu siuntimas', 'to'):
                        # perstumiu
                        # laiko cooldown neskaiciuoju tam, kad visus visus karius galetu siusti toliau
                        if random() <= strength_probability:
                            client.send(f'ATAKA={loc};{next_city_loc};{city.inhabitants}')

                except ValueError: # empty list in function min()
                    pass





# NUO CIA NEREDAGUOTA
def start(players: int, server_ip: str, strength: float) -> None:
    """Prisijungia prie žaidimo ir paleidžia išmaniojo boto strategijas.

    Args:
        players: Laukiamų žaidėjų skaičius.
        server_ip: Serverio IP adresas.
        strength: Boto stiprumo koeficientas nuo nulio iki vieneto.

    Returns:
        Nieko negrąžina.
    """
    global my_gold, strength_probability
    
    # nustatomas boto stiprumas pagal kliento nora. Jeigu pateikiama netinkama reiksme, paliekama numatytoji.
    if 0 < strength <= 1:
        strength_probability = strength
    else:
        print(f'Wrong bot strength value ({strength}), using default ({strength_probability})')

    client.connect(server_ip)

    
    # pradedu funkcijas
    Thread(target=receiver, args=(), daemon=True).start()
    Thread(target=cooldown, args=(), daemon=True).start()





    # prisijungiu i zaidima, kuriame zmogus paprase boto
    client.send(f'NORIU ZAISTI={players};bot')
    # laukiu, kol receiver Thread'as gaus is serverio spalva
    while my_color == '':
        sleep(.05)




    # laikas nuo laiko pastumiu visus karius fronto linijos link
    Thread(target=push_to_front, args=(), daemon=True).start()
    # zaidimo loopas
    while client.game_status == 'ZAIDIMAS':
        sleep(random())

        bigger_goals = {
            'upgrading cities': [], # liste yra imanomi veiksmai bei taskais ivertintas sprendimo gerumas, pvz. [['azerbaidzanas->rusija,estija->rusija', 100], [], ...]
            'mass attacks': [],
            'missile launch': []
        }

        my_cities = {loc: city for loc, city in cities.items() if city.owner == my_color}
        bordering_enemy_cities = {loc: city for loc, city in cities.items() if city.owner != my_color and my_color in [cities[l].owner for l in borders[loc].split(',')]}
        
        # upgrading cities
        for loc, city in my_cities.items():
            if not city.armoured:
                my_troops_around = sum([cities[l].inhabitants for l in borders[loc].split(',') if cities[l].owner == my_color and is_available(l, 'kariu siuntimas', 'from') and is_available(loc, 'kariu siuntimas', 'from')])
                enemies_around = sum([cities[l].inhabitants for l in borders[loc].split(',') if cities[l].owner not in (my_color, 'NOBODY')])
                
                if enemies_around == 0:
                    if my_troops_around+city.inhabitants >= 300:
                        my_cities_of_action = [cities[l] for l in borders[loc].split(',') if cities[l].owner == my_color and is_available(l, 'kariu siuntimas', 'from') and is_available(loc, 'kariu siuntimas', 'from')]
                        action_str = ','.join([f'{x.location}->{loc}' for x in my_cities_of_action])
                        bigger_goals['upgrading cities'].append( (action_str, city.inhabitants) )
        
        # mass attacks
        for loc, city in bordering_enemy_cities.items():
            my_troops_around = sum([cities[l].inhabitants for l in borders[loc].split(',') if cities[l].owner == my_color and is_available(l, 'kariu siuntimas', 'from') and is_available(loc, 'kariu siuntimas', 'from')])
            enemies_around = sum([cities[l].inhabitants for l in borders[loc].split(',') if cities[l].owner not in (my_color, 'NOBODY')])
            
            if my_troops_around >= city.inhabitants*1.1 and my_troops_around - city.inhabitants > enemies_around: # jeigu gyventoju skaicius puolama miesta virsija dvigubai ir priesas negales perimti teritorijos
                my_cities_of_action = [cities[l] for l in borders[loc].split(',') if cities[l].owner == my_color and is_available(l, 'kariu siuntimas', 'from') and is_available(loc, 'kariu siuntimas', 'from')]
                action_str = ','.join([f'{x.location}->{loc}' for x in my_cities_of_action])
                bigger_goals['mass attacks'].append( (action_str, my_troops_around - city.inhabitants - enemies_around) )

        # missile launch
        if my_gold >= MISSILE_PRICE:
            my_nuclear_cities = [cities[loc] for loc in nuclear_cities if cities[loc].owner == my_color]
            for nuclear_city in my_nuclear_cities:
                reachable_enemy_cities = [city for city in cities.values() if city.owner not in (my_color, 'NOBODY') and city.dist_to(nuclear_city.x, nuclear_city.y) <= MISSILE_RADIUS]
                for reachable_city in reachable_enemy_cities:
                    reachable_city_affected_cities = [ c for c in cities.values() if c.dist_to(reachable_city.x, reachable_city.y) <= SPLASH_RADIUS ]
                    my_people = sum( [c.inhabitants for c in reachable_city_affected_cities if c.owner == my_color] )
                    all_people = sum( [c.inhabitants for c in reachable_city_affected_cities] )
                    enemy_people = all_people - my_people

                    if ((my_people*3 < enemy_people+reachable_city.inhabitants and reachable_city.inhabitants >= 100) or reachable_city.armoured) and is_available(f'{reachable_city.location}', 'raketos paleidimas', 'to'): # kad neprarasciau didelio kiekio gyventoju
                        score = (enemy_people/2 + reachable_city.inhabitants) + (100 * reachable_city.dist_to(nuclear_city.x, nuclear_city.y) / DIAGONAL) # iskaiciuoju ir miestu tarpusavio atstuma
                        score *= 3 if reachable_city.armoured else 1 # jei patobulintas prieso miestas, score padidinti 3x
                        bigger_goals['missile launch'].append( (f'{nuclear_city.location}->{reachable_city.location}', score) )


        # randu geriausius kiekvienos strategijos variantus
        best_goal_options = {}
        for goal, option in bigger_goals.items():
            if len(option) != 0:
                best_goal_options[goal] = max(option, key=lambda x: x[1])

        missile_launch = False
        # issirenku strategija
        if 'mass attacks' in best_goal_options:
            best_actions = best_goal_options['mass attacks'][0].split(',')
        elif 'upgrading cities' in best_goal_options:
            best_actions = best_goal_options['upgrading cities'][0].split(',')
        elif 'missile launch' in best_goal_options:
            missile_launch = True
            best_actions = best_goal_options['missile launch'][0].split('->')
        else:
            best_actions = []



        # atlieku veiksmus
        if random() <= strength_probability:
            if missile_launch:
                start_loc, targ_loc = best_actions
                client.send(f'NAUJA RAKETA={start_loc};{targ_loc}')
                flight_time = cities[start_loc].dist_to( cities[targ_loc].x, cities[targ_loc].y ) * 3.3 / 140 + 2 # skaiciuojama sekundemis. Paimta is serverio skaiciavimu sirenos trukmei
                actions_happening.append( ['->'.join(best_actions), flight_time, 'raketos paleidimas'] )
                my_gold -= MISSILE_PRICE
            else:
                for a in best_actions:
                    start_loc, targ_loc = a.split('->')
                    client.send(f'ATAKA={start_loc};{targ_loc};{cities[start_loc].inhabitants}')
                    actions_happening.append( [a, cities[start_loc].inhabitants*.1, 'kariu siuntimas'] ) # per tiek laiko bus issiusti visi kariai is teritorijos


    client.disconnect()
