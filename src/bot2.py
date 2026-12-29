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
from objects import Troop
from threading import Thread
import client
from time import sleep
from random import random
from all_cities import cities, borders
from common import DIAGONAL, colors, MISSILE_PRICE, MISSILE_RADIUS, SPLASH_RADIUS, nuclear_cities, default_bot_strength

actions_happening = []
human_player_cols = []
probability = default_bot_strength # numatytoji reiksme

troops = {}



# boto informacija
my_color = ''
my_gold = 0




def receiver():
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
                if id in troops.keys():
                    troops[id].x = x
                    troops[id].y = y
                else:
                    # sukuriu nauja troopa
                    if targ_loc in cities.keys():
                        new_troop = Troop(id, cities[start_loc], cities[targ_loc])
                    else:
                        new_troop = Troop(id, cities[start_loc], 'tarpinis miestas')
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


def cooldown():
    global actions_happening

    while True:
        sleep(1)

        # working cooldowning process
        for i in range(len(actions_happening)):
            actions_happening[i][1] -= 1

        # removing expired cooldowns
        for direction, secs_left, action in actions_happening:
            if secs_left <= 0:
                actions_happening.remove([direction, secs_left, action])



def is_available(l, action, dir):
    for from_loc, to_loc in [x[0].split('->') for x in [a for a in actions_happening if a[2] == action]]:
        if (dir == 'from' and l == from_loc) or (dir == 'to' and l == to_loc):
            return False
    return True


def find_graph_center(graph):
    graph_radius = min( vertex_eccentricity(loc, graph) for loc in graph.keys() )
    graph_centers = [loc for loc in graph.keys() if vertex_eccentricity(loc, graph) == graph_radius]
    if (len(graph_centers) <= 0):
        return None
    return graph_centers[0] # return first center

def vertex_eccentricity(loc, graph):
    # calculates the eccentricity of a vertex in a graph
    distances = {v: float('inf') for v in graph.keys()}
    distances[loc] = 0
    visited = set()

    while len(visited) < len(graph):
        current_loc = min( (v for v in distances if v not in visited) , key=distances.get)
        visited.add(current_loc)

        for neighbor in borders[current_loc].split(','):
            if neighbor in graph.keys() and neighbor not in visited:
                distance = distances[current_loc] + sum(to_dijkstra_distances(dijkstra(current_loc, neighbor, graph)))
                if distance < distances[neighbor]:
                    distances[neighbor] = distance

    return max(distances.values())

def to_dijkstra_distances(path_locs):
    dists = []
    for i in range(len(path_locs)-1):
        dists.append(cities[path_locs[i]].dist_to(cities[path_locs[i+1]].x, cities[path_locs[i+1]].y))
    return dists

def dijkstra(start_loc, target_loc, graph):
    # Dijkstra's algorithm to find the shortest path from start_loc to target_loc
    d = {loc: float('inf') for loc in graph.keys()}
    d[start_loc] = 0
    visited = {}
    prec = {}

    while d:
        current_loc = min(d, key=d.get)
        current_distance = d[current_loc]

        if current_loc == target_loc:
            break

        for neighbor in borders[current_loc].split(','):
            if neighbor in visited or neighbor not in graph.keys():
                continue
            distance = current_distance + graph[current_loc].dist_to(graph[neighbor].x, graph[neighbor].y)
            if distance < d[neighbor]:
                d[neighbor] = distance
                prec[neighbor] = current_loc

        visited[current_loc] = current_distance
        del d[current_loc]

    path = []
    while target_loc in prec:
        path.insert(0, target_loc)
        target_loc = prec[target_loc]
    if path:
        path.insert(0, start_loc)

    return path


def do_i_have_nuclear_launch_site():
    for key in nuclear_cities.keys():
        if cities[key].owner == my_color:
            return True
    return False

# def average_territory_pos(all_territories):
#     # suskaiciuoju vidutines abieju asiu visu priesininko miestu koordinates
#     if len(all_territories) == 0:
#         return False, -1, -1 # praleisti kariu stumima
#     avg_x = sum([t.x for t in all_territories.values()]) / len(all_territories)
#     avg_y = sum([t.y for t in all_territories.values()]) / len(all_territories)

#     max_inhabs = max(all_territories.values(), key=lambda x:x.inhabitants).inhabitants
#     k = .5
#     # koreguoju vidutines koordinates pagal miestuose esancius troopus
#     for t in all_territories.values():
#         if t.x < avg_x:
#             avg_x -= t.inhabitants/max_inhabs*t.dist_to(avg_x, avg_y)*k
#         elif t.x > avg_x:
#             avg_x += t.inhabitants/max_inhabs*t.dist_to(avg_x, avg_y)*k
#         if t.y < avg_y:
#             avg_y -= t.inhabitants/max_inhabs*t.dist_to(avg_x, avg_y)*k
#         elif t.y > avg_y:
#             avg_y += t.inhabitants/max_inhabs*t.dist_to(avg_x, avg_y)*k
    
#     return True, avg_x, avg_y


def push_to_front():
    global actions_happening
    while 1:
        push = False
        target_loc = None
        sleep(5+random())

        # ar botas turi bent viena raketu paleidimo aikstele
        if not do_i_have_nuclear_launch_site():
            # randu artimiausia aikstele ir pasiimu
            
            # mano teritoriju grafo centras
            my_center = find_graph_center({loc: city for loc, city in cities.items() if city.owner == my_color})
            if (my_center is None):
                continue

            # artimiausia aikstele
            closest_nucl_site = min([cities[loc] for loc in nuclear_cities.keys()], key=lambda x:dijkstra(my_center, x.location, cities))
            target_loc = closest_nucl_site.location
            push = True
        else:
            # surandu pranasiausio priesininko teritoriju geografini centra

            # surandu visu priesininku visas teritorijas
            enemies = {}
            for enemy_col in [c for c in colors.keys() if c != my_color]:
                enemy_cities = {loc: city for loc, city in cities.items() if city.owner == enemy_col}
                enemies[enemy_col] = enemy_cities
            # atrenku daugiausia teritoriju turincio zaidejo teritorijas
            all_territories = max(enemies.values(), key=lambda x:len(x.values()))

            # prieso teritoriju grafo centras
            enemy_center = find_graph_center(all_territories)
            if (enemy_center is None):
                continue

            target_loc = enemy_center
            push = True


        # stumiu visus karius link ten
        if push:
            my_cities = {loc: city for loc, city in cities.items() if city.owner == my_color}
            for loc, city in my_cities.items():
                try:
                    # randu arciau tikslo esancia besilieciancia teritorija
                    next_city_loc = dijkstra(loc, target_loc, cities)[1]
                    if cities[next_city_loc].owner == my_color and is_available(loc, 'kariu siuntimas', 'from') and is_available(loc, 'kariu siuntimas', 'to') and is_available(next_city_loc, 'kariu siuntimas', 'from'):
                        # perstumiu
                        # laiko cooldown neskaiciuoju tam, kad visus visus karius galetu siusti toliau
                        if random() <= probability:
                            client.send(f'ATAKA={loc};{next_city_loc};{city.inhabitants}')

                except ValueError: # empty list in function min()
                    pass



def start(players, server_ip, strength):
    global my_gold, probability
    
    # nustatomas boto stiprumas pagal kliento nora. Jeigu pateikiama netinkama reiksme, paliekama numatytoji.
    if 0 < strength <= 1:
        probability = strength
    else:
        print(f'Wrong bot strength value ({strength}), using default ({probability})')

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
            my_nuclear_cities = [cities[loc] for loc in nuclear_cities.keys() if cities[loc].owner == my_color]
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
        if 'mass attacks' in best_goal_options.keys():
            best_actions = best_goal_options['mass attacks'][0].split(',')
        elif 'upgrading cities' in best_goal_options.keys():
            best_actions = best_goal_options['upgrading cities'][0].split(',')
        elif 'missile launch' in best_goal_options.keys():
            missile_launch = True
            best_actions = best_goal_options['missile launch'][0].split('->')
        else:
            best_actions = []



        # atlieku veiksmus
        if random() <= probability:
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
